<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import { getOfflineIcon } from '../lib/offlineIcons';
  import { isSafeLocalImgSrc, sanitizeCssColor, sanitizeCssGradient, sanitizeHfFontFamily } from '../lib/sanitizeHtml';
  import {
    defaultSlideMaster,
    resolveEffectiveSlideHf,
    resolveSlideHfZones
  } from './slides/slideMeta';
  import type {
    ConnectorPort,
    ConnectorStyle,
    DeckThemeSpec,
    GrammarFinding,
    SlideData,
    SlideElement,
    SlideHeaderFooterConfig,
    SlideHfZone,
    SlideMasterConfig
  } from '../lib/bridge';

  interface Props {
    slide: SlideData;
    theme: DeckThemeSpec;
    slideNumber?: number;
    totalSlides?: number;
    deckTitle?: string;
    sectionName?: string;
    dialect?: string;
    headerFooter?: SlideHeaderFooterConfig;
    slideMaster?: SlideMasterConfig;
    masterMode?: boolean;
    connectorTool?: ConnectorStyle | null;
    selectedId?: string | null;
    selectedIds?: string[];
    readonly?: boolean;
    mini?: boolean;
    revealStep?: number | null;
    findingsByElement?: Record<string, GrammarFinding[]>;
    hiddenElementIds?: string[];
    onSelect?: (id: string | null, additive?: boolean) => void;
    onMarqueeSelect?: (ids: string[], additive: boolean) => void;
    onAltCloneDrag?: (ids: string[]) => { primaryId: string; origins: Record<string, { x: number; y: number }> } | null;
    onUpdateElement?: (id: string, patch: Partial<SlideElement>, commit?: boolean) => void;
    onMoveGroup?: (deltas: Record<string, { x: number; y: number }>, commit?: boolean) => void;
    onCreateConnector?: (conn: {
      style: ConnectorStyle;
      start_el_id: string;
      start_port: ConnectorPort;
      end_el_id: string;
      end_port: ConnectorPort;
      x1: number;
      y1: number;
      x2: number;
      y2: number;
    }) => void;
    onQuickAction?: (action: 'duplicate' | 'front' | 'delete', id: string) => void;
    onHoverFinding?: (payload: { elementId: string; finding: GrammarFinding; rect: DOMRect } | null) => void;
    onUpdateHeaderFooterZone?: (zone: SlideHfZone, value: string) => void;
    onOpenHeaderFooterModal?: () => void;
  }

  let {
    slide,
    theme,
    slideNumber = 1,
    totalSlides = 1,
    deckTitle = '',
    sectionName = '',
    dialect = 'en-US',
    headerFooter,
    slideMaster,
    masterMode = false,
    connectorTool = null,
    selectedId = null,
    selectedIds = [],
    readonly = false,
    mini = false,
    revealStep = null,
    findingsByElement = {},
    hiddenElementIds = [],
    onSelect,
    onMarqueeSelect,
    onAltCloneDrag,
    onUpdateElement,
    onMoveGroup,
    onCreateConnector,
    onQuickAction,
    onHoverFinding,
    onUpdateHeaderFooterZone,
    onOpenHeaderFooterModal
  }: Props = $props();

  let stageEl = $state<HTMLDivElement | null>(null);
  let stageWidth = $state(960);
  let editingId = $state<string | null>(null);
  let hfInlineBand = $state<'header' | 'footer' | null>(null);

  const resolvedMaster = $derived<SlideMasterConfig>({ ...defaultSlideMaster(), ...(slideMaster ?? {}) });
  const effectiveHf = $derived<SlideHeaderFooterConfig>(resolveEffectiveSlideHf(headerFooter, slide));
  const resolvedHf = $derived(
    resolveSlideHfZones({
      hf: effectiveHf,
      slide,
      slideNumber,
      totalSlides,
      deckTitle,
      sectionName,
      locale: dialect === 'en-GB' ? 'en-GB' : 'en-US'
    })
  );
  const hfColor = $derived(sanitizeCssColor(effectiveHf.color, '') || theme.muted);
  const hfFontCss = $derived.by(() => {
    const ff = sanitizeHfFontFamily(effectiveHf.font_family);
    return ff ? `'${ff}', system-ui, sans-serif` : 'inherit';
  });
  const masterAccentColor = $derived(sanitizeCssColor(resolvedMaster.accent_bar_color, '') || theme.accent);
  const masterLogoSafe = $derived(isSafeLocalImgSrc(resolvedMaster.logo_url));
  const showMasterGraphics = $derived(!Boolean(slide.hide_master_graphics));

  async function openInlineSlideHf(band: 'header' | 'footer', focusSlot: 'left' | 'center' | 'right' = 'left') {
    if (readonly || mini) return;
    hfInlineBand = band;
    onSelect?.(null);
    await tick();
    const inp = stageEl?.querySelector<HTMLInputElement>(`input[data-shf="${band}_${focusSlot}"]`);
    inp?.focus();
    inp?.select();
  }

  function contrastInkForHex(color: string | undefined): string {
    const raw = (color || '').trim().replace(/^#/, '');
    const full = raw.length === 3 ? raw.split('').map((c) => c + c).join('') : raw;
    if (!/^[0-9a-fA-F]{6}$/.test(full)) return '#ffffff';
    const r = parseInt(full.slice(0, 2), 16) / 255;
    const g = parseInt(full.slice(2, 4), 16) / 255;
    const b = parseInt(full.slice(4, 6), 16) / 255;
    const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    return lum > 0.45 ? '#0b0b0d' : '#ffffff';
  }

  // Magnetic snap guide lines & equal-spacing guides in 0..100% coordinates
  let snapX = $state<number | null>(null);
  let snapY = $state<number | null>(null);
  interface SpacingGuide {
    axis: 'h' | 'v';
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    label: string;
  }
  let spacingGuides = $state<SpacingGuide[]>([]);

  // Marquee (rubber-band) multi-select state
  let marquee = $state<{
    startX: number;
    startY: number;
    curX: number;
    curY: number;
    additive: boolean;
    moved: boolean;
  } | null>(null);
  let suppressNextStageClick = false;
  const hiddenSet = $derived.by(() => new Set(hiddenElementIds));

  // Pointer drag / resize / rotate interaction state
  type DragMode =
    | 'move'
    | 'rotate'
    | 'nw'
    | 'n'
    | 'ne'
    | 'e'
    | 'se'
    | 's'
    | 'sw'
    | 'w';

  let dragState: {
    mode: DragMode;
    elId: string;
    startClientX: number;
    startClientY: number;
    origX: number;
    origY: number;
    origW: number;
    origH: number;
    origRot: number;
    groupOrigins: Record<string, { x: number; y: number }>;
    centerPxX: number;
    centerPxY: number;
    moved: boolean;
  } | null = null;

  const activeSelectionSet = $derived.by(() => {
    const s = new Set<string>(selectedIds);
    if (selectedId) s.add(selectedId);
    return s;
  });

  let ro: ResizeObserver | null = null;

  const scaleFactor = $derived(Math.max(0.14, stageWidth / 960));

  const orderedElements = $derived.by(() => {
    const els = slide.elements ?? [];
    return [...els].sort((a, b) => (a.z ?? 0) - (b.z ?? 0));
  });

  const nonConnectorElements = $derived.by(() =>
    orderedElements.filter((el) => el.kind !== 'connector')
  );

  const connectorElements = $derived.by(() =>
    orderedElements.filter((el) => el.kind === 'connector')
  );

  const elementMap = $derived.by(() => {
    const m = new Map<string, SlideElement>();
    for (const el of slide.elements ?? []) m.set(el.id, el);
    return m;
  });

  // Smart Connector Port & Routing Helpers (960 x 540 logical SVG space for crisp non-distorted arrowheads)
  const SVG_W = 960;
  const SVG_H = 540;
  const PORTS: ConnectorPort[] = ['top', 'right', 'bottom', 'left'];

  function getElementPortPct(el: SlideElement, port: ConnectorPort): { x: number; y: number } {
    if (port === 'top') return { x: el.x + el.w / 2, y: el.y };
    if (port === 'bottom') return { x: el.x + el.w / 2, y: el.y + el.h };
    if (port === 'left') return { x: el.x, y: el.y + el.h / 2 };
    return { x: el.x + el.w, y: el.y + el.h / 2 };
  }

  function resolveConnectorEndpoints(conn: SlideElement): {
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    startPort: ConnectorPort;
    endPort: ConnectorPort;
  } {
    const sp: ConnectorPort = (conn.start_port as ConnectorPort) || 'right';
    const ep: ConnectorPort = (conn.end_port as ConnectorPort) || 'left';
    const startEl = conn.start_el_id ? elementMap.get(conn.start_el_id) : undefined;
    const endEl = conn.end_el_id ? elementMap.get(conn.end_el_id) : undefined;
    const p1 = startEl ? getElementPortPct(startEl, sp) : { x: conn.x1 ?? 20, y: conn.y1 ?? 50 };
    const p2 = endEl ? getElementPortPct(endEl, ep) : { x: conn.x2 ?? 60, y: conn.y2 ?? 50 };
    return { x1: p1.x, y1: p1.y, x2: p2.x, y2: p2.y, startPort: sp, endPort: ep };
  }

  function portNormal(port: ConnectorPort): { nx: number; ny: number } {
    if (port === 'top') return { nx: 0, ny: -1 };
    if (port === 'bottom') return { nx: 0, ny: 1 };
    if (port === 'left') return { nx: -1, ny: 0 };
    return { nx: 1, ny: 0 };
  }

  function buildConnectorSvgPath(
    x1Pct: number,
    y1Pct: number,
    x2Pct: number,
    y2Pct: number,
    style: ConnectorStyle,
    startPort: ConnectorPort,
    endPort: ConnectorPort
  ): { d: string; endAngleDeg: number; startAngleDeg: number } {
    const x1 = (x1Pct / 100) * SVG_W;
    const y1 = (y1Pct / 100) * SVG_H;
    const x2 = (x2Pct / 100) * SVG_W;
    const y2 = (y2Pct / 100) * SVG_H;

    if (style === 'elbow') {
      const horizStart = startPort === 'left' || startPort === 'right';
      const horizEnd = endPort === 'left' || endPort === 'right';
      let d = '';
      let prevX = x1;
      let prevY = y1;
      let nextX = x2;
      let nextY = y2;
      if (horizStart && horizEnd) {
        const midX = (x1 + x2) / 2;
        d = `M ${x1.toFixed(1)} ${y1.toFixed(1)} L ${midX.toFixed(1)} ${y1.toFixed(1)} L ${midX.toFixed(1)} ${y2.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)}`;
        prevX = midX;
        prevY = y2;
        nextX = midX;
        nextY = y1;
      } else if (!horizStart && !horizEnd) {
        const midY = (y1 + y2) / 2;
        d = `M ${x1.toFixed(1)} ${y1.toFixed(1)} L ${x1.toFixed(1)} ${midY.toFixed(1)} L ${x2.toFixed(1)} ${midY.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)}`;
        prevX = x2;
        prevY = midY;
        nextX = x1;
        nextY = midY;
      } else if (horizStart) {
        d = `M ${x1.toFixed(1)} ${y1.toFixed(1)} L ${x2.toFixed(1)} ${y1.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)}`;
        prevX = x2;
        prevY = y1;
        nextX = x2;
        nextY = y1;
      } else {
        d = `M ${x1.toFixed(1)} ${y1.toFixed(1)} L ${x1.toFixed(1)} ${y2.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)}`;
        prevX = x1;
        prevY = y2;
        nextX = x1;
        nextY = y2;
      }
      return {
        d,
        endAngleDeg: (Math.atan2(y2 - prevY, x2 - prevX) * 180) / Math.PI,
        startAngleDeg: (Math.atan2(y1 - nextY, x1 - nextX) * 180) / Math.PI
      };
    }

    if (style === 'curved') {
      const dist = Math.hypot(x2 - x1, y2 - y1);
      const handle = Math.max(36, Math.min(180, dist * 0.42));
      const n1 = portNormal(startPort);
      const n2 = portNormal(endPort);
      const cx1 = x1 + n1.nx * handle;
      const cy1 = y1 + n1.ny * handle;
      const cx2 = x2 + n2.nx * handle;
      const cy2 = y2 + n2.ny * handle;
      const d = `M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${cx1.toFixed(1)} ${cy1.toFixed(1)}, ${cx2.toFixed(1)} ${cy2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`;
      return {
        d,
        endAngleDeg: (Math.atan2(y2 - cy2, x2 - cx2) * 180) / Math.PI,
        startAngleDeg: (Math.atan2(y1 - cy1, x1 - cx1) * 180) / Math.PI
      };
    }

    return {
      d: `M ${x1.toFixed(1)} ${y1.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)}`,
      endAngleDeg: (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI,
      startAngleDeg: (Math.atan2(y1 - y2, x1 - x2) * 180) / Math.PI
    };
  }

  function findNearestSnapPort(
    pxPct: number,
    pyPct: number,
    excludeElId = ''
  ): { elId: string; port: ConnectorPort; x: number; y: number } | null {
    let best: { elId: string; port: ConnectorPort; x: number; y: number; dist: number } | null = null;
    for (const el of nonConnectorElements) {
      if (el.id === excludeElId || hiddenSet.has(el.id)) continue;
      for (const port of PORTS) {
        const pt = getElementPortPct(el, port);
        const d = Math.hypot(pt.x - pxPct, pt.y - pyPct);
        if (d <= 4.5 && (!best || d < best.dist)) {
          best = { elId: el.id, port, x: pt.x, y: pt.y, dist: d };
        }
      }
    }
    return best ? { elId: best.elId, port: best.port, x: best.x, y: best.y } : null;
  }

  // Interactive Connector Creation / Endpoint Re-Snap Drag State
  let connDraft = $state<{
    style: ConnectorStyle;
    startElId: string;
    startPort: ConnectorPort;
    x1: number;
    y1: number;
    endElId: string;
    endPort: ConnectorPort;
    x2: number;
    y2: number;
  } | null>(null);

  let connHandleDrag = $state<{
    connId: string;
    end: 'start' | 'end';
  } | null>(null);

  const showAnchorPorts = $derived(
    !readonly && !mini && (connectorTool !== null || connDraft !== null || connHandleDrag !== null)
  );

  function startConnectorFromPort(el: SlideElement, port: ConnectorPort, e: PointerEvent) {
    if (readonly || mini || !connectorTool) return;
    e.preventDefault();
    e.stopPropagation();
    const pt = getElementPortPct(el, port);
    connDraft = {
      style: connectorTool,
      startElId: el.id,
      startPort: port,
      x1: pt.x,
      y1: pt.y,
      endElId: '',
      endPort: port === 'left' ? 'right' : port === 'right' ? 'left' : port === 'top' ? 'bottom' : 'top',
      x2: pt.x,
      y2: pt.y
    };
    window.addEventListener('pointermove', onConnectorDragMove);
    window.addEventListener('pointerup', onConnectorDragUp);
  }

  function startConnectorEndpointDrag(conn: SlideElement, end: 'start' | 'end', e: PointerEvent) {
    if (readonly || mini || conn.locked) return;
    e.preventDefault();
    e.stopPropagation();
    connHandleDrag = { connId: conn.id, end };
    window.addEventListener('pointermove', onConnectorDragMove);
    window.addEventListener('pointerup', onConnectorDragUp);
  }

  function onConnectorDragMove(e: PointerEvent) {
    if (!stageEl) return;
    const rect = stageEl.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const px = Math.max(-20, Math.min(120, ((e.clientX - rect.left) / rect.width) * 100));
    const py = Math.max(-20, Math.min(120, ((e.clientY - rect.top) / rect.height) * 100));

    if (connDraft) {
      const snap = findNearestSnapPort(px, py, connDraft.startElId);
      if (snap) {
        connDraft = { ...connDraft, endElId: snap.elId, endPort: snap.port, x2: snap.x, y2: snap.y };
      } else {
        const dx = px - connDraft.x1;
        const dy = py - connDraft.y1;
        const guessPort: ConnectorPort =
          Math.abs(dx) >= Math.abs(dy) ? (dx >= 0 ? 'left' : 'right') : dy >= 0 ? 'top' : 'bottom';
        connDraft = { ...connDraft, endElId: '', endPort: guessPort, x2: px, y2: py };
      }
      return;
    }

    if (connHandleDrag) {
      const conn = elementMap.get(connHandleDrag.connId);
      if (!conn) return;
      const excludeId = connHandleDrag.end === 'start' ? (conn.end_el_id || '') : (conn.start_el_id || '');
      const snap = findNearestSnapPort(px, py, excludeId);
      if (connHandleDrag.end === 'start') {
        onUpdateElement?.(
          conn.id,
          snap
            ? { start_el_id: snap.elId, start_port: snap.port, x1: snap.x, y1: snap.y }
            : { start_el_id: '', x1: Number(px.toFixed(2)), y1: Number(py.toFixed(2)) },
          false
        );
      } else {
        onUpdateElement?.(
          conn.id,
          snap
            ? { end_el_id: snap.elId, end_port: snap.port, x2: snap.x, y2: snap.y }
            : { end_el_id: '', x2: Number(px.toFixed(2)), y2: Number(py.toFixed(2)) },
          false
        );
      }
    }
  }

  function onConnectorDragUp() {
    window.removeEventListener('pointermove', onConnectorDragMove);
    window.removeEventListener('pointerup', onConnectorDragUp);
    if (connDraft) {
      const dist = Math.hypot(connDraft.x2 - connDraft.x1, connDraft.y2 - connDraft.y1);
      if (dist > 2.5 || connDraft.endElId) {
        onCreateConnector?.({
          style: connDraft.style,
          start_el_id: connDraft.startElId,
          start_port: connDraft.startPort,
          end_el_id: connDraft.endElId,
          end_port: connDraft.endPort,
          x1: Number(connDraft.x1.toFixed(2)),
          y1: Number(connDraft.y1.toFixed(2)),
          x2: Number(connDraft.x2.toFixed(2)),
          y2: Number(connDraft.y2.toFixed(2))
        });
      }
      connDraft = null;
    }
    if (connHandleDrag) {
      onUpdateElement?.(connHandleDrag.connId, {}, true);
      connHandleDrag = null;
    }
  }

  const stageBgStyle = $derived.by(() => {
    const bg = slide.background;
    const safeGrad = sanitizeCssGradient(bg?.gradient);
    if (safeGrad) {
      return `background: ${safeGrad};`;
    }
    const safeBg = sanitizeCssColor(bg?.color, '');
    if (safeBg) return `background-color: ${safeBg};`;
    return `background-color: ${sanitizeCssColor(theme.bg, '#0f172a')};`;
  });

  const CHART_PALETTE = ['#FF7A3D', '#38BDF8', '#A855F7', '#10B981', '#F59E0B', '#EC4899', '#6366F1', '#14B8A6'];

  function resolveImageClipPath(el: SlideElement): string {
    const cs = el.crop_shape || 'rect';
    if (cs === 'circle') return 'ellipse(50% 50% at 50% 50%)';
    if (cs === 'diamond') return 'polygon(50% 0%, 100% 50%, 50% 100%, 0% 50%)';
    if (cs === 'hexagon') return 'polygon(25% 0%, 75% 0%, 100% 50%, 75% 100%, 25% 100%, 0% 50%)';
    if (cs === 'pill') return 'inset(0% round 999px)';
    if (cs === 'triangle') return 'polygon(50% 0%, 100% 100%, 0% 100%)';
    if (cs === 'rounded') return `inset(0% round ${Math.max(8, Math.round((el.radius || 18) * scaleFactor))}px)`;
    return '';
  }

  function resolveImageFilter(el: SlideElement): string {
    const cf = el.color_filter || 'none';
    if (cf === 'grayscale') return 'grayscale(100%)';
    if (cf === 'warm') return 'sepia(35%) saturate(135%) brightness(103%)';
    if (cf === 'high_contrast') return 'contrast(138%) saturate(118%)';
    if (cf === 'soft_fade') return 'brightness(108%) contrast(86%) saturate(78%)';
    return 'none';
  }

  const SAFE_SVG_D_RE = /^[0-9MmLlHhVvCcSsQqTtAaZz.,\s-]+$/;
  function safeSvgPaths(el: SlideElement): Array<{ d: string; op: string }> {
    return (el.svg_paths ?? [])
      .filter((p) => typeof p?.d === 'string' && SAFE_SVG_D_RE.test(p.d.trim()))
      .map((p) => ({ d: p.d.trim(), op: p.op || 'add' }));
  }

  function assetUrl(el: SlideElement): string {
    if (!el.filename) return '';
    return el.src_kind === 'media'
      ? `/media/${encodeURIComponent(el.filename)}`
      : `/gallery/${encodeURIComponent(el.filename)}`;
  }

  function resolveTextColor(el: SlideElement): string {
    const safeCustom = sanitizeCssColor(el.color, '');
    if (safeCustom) return safeCustom;
    if (el.role === 'subheading') {
      return sanitizeCssColor(slide.layout === 'title' ? theme.muted : theme.accent, '#94a3b8');
    }
    return sanitizeCssColor(theme.ink, '#f8fafc');
  }

  function sanitizeFontFamily(raw: string | undefined): string {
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

  function computeDisplayFontPx(el: SlideElement): number {
    const basePx = (el.font_size || 20) * scaleFactor;
    if (!el.auto_fit) return Math.max(6, Math.round(basePx));
    const text = (el.text || '').trim();
    if (!text) return Math.max(6, Math.round(basePx));
    const boxW = Math.max(40, (el.w / 100) * stageWidth - 12);
    const boxH = Math.max(20, (el.h / 100) * (stageWidth * (9 / 16)) - 8);
    const lh = el.line_height || 1.28;
    const rawLines = text.split('\n');
    let sz = basePx;
    while (sz > 8) {
      const charsPerLine = Math.max(4, Math.floor(boxW / (sz * 0.56)));
      let wrappedLines = 0;
      for (const ln of rawLines) {
        wrappedLines += Math.max(1, Math.ceil(Math.max(1, ln.length) / charsPerLine));
      }
      if (wrappedLines * sz * lh <= boxH) break;
      sz -= 1;
    }
    return Math.max(7, Math.round(sz));
  }

  function formatDisplayLines(el: SlideElement): string[] {
    const raw = (el.text || '').split('\n');
    if (!el.bullets) return raw;
    return raw.map((ln) => {
      const t = ln.trim();
      if (!t) return '';
      return t.startsWith('•') || t.startsWith('-') ? t : `• ${t}`;
    });
  }

  function startDrag(e: PointerEvent, el: SlideElement, mode: DragMode) {
    if (readonly || mini) return;
    e.stopPropagation();
    const additive = e.shiftKey && mode === 'move' && !e.altKey;
    if (!e.altKey) {
      onSelect?.(el.id, additive);
    }
    if (additive || el.locked) return;
    if (editingId === el.id && mode === 'move') return;

    const rect = stageEl?.getBoundingClientRect();
    if (!rect) return;
    const cx = rect.left + ((el.x + el.w / 2) / 100) * rect.width;
    const cy = rect.top + ((el.y + el.h / 2) / 100) * rect.height;

    let dragElId = el.id;
    let groupOrigins: Record<string, { x: number; y: number }> = {};

    // Alt + Drag: clone selected element(s) at drag start (1 undo snapshot) and drag the clone(s)
    if (mode === 'move' && e.altKey && onAltCloneDrag) {
      const idsToClone =
        activeSelectionSet.has(el.id) && activeSelectionSet.size > 1
          ? Array.from(activeSelectionSet)
          : [el.id];
      const cloned = onAltCloneDrag(idsToClone);
      if (cloned) {
        dragElId = cloned.primaryId;
        if (Object.keys(cloned.origins).length > 1) {
          groupOrigins = cloned.origins;
        }
      }
    } else if (mode === 'move' && activeSelectionSet.has(el.id) && activeSelectionSet.size > 1) {
      for (const item of slide.elements ?? []) {
        if (activeSelectionSet.has(item.id) && !item.locked) {
          groupOrigins[item.id] = { x: item.x, y: item.y };
        }
      }
    }

    dragState = {
      mode,
      elId: dragElId,
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: el.x,
      origY: el.y,
      origW: el.w,
      origH: el.h,
      origRot: el.rotation ?? 0,
      groupOrigins,
      centerPxX: cx,
      centerPxY: cy,
      moved: false
    };
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
  }

  function startMarquee(e: PointerEvent) {
    if (readonly || mini || e.button !== 0 || !stageEl) return;
    if (e.target !== stageEl) return;
    const rect = stageEl.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const sx = ((e.clientX - rect.left) / rect.width) * 100;
    const sy = ((e.clientY - rect.top) / rect.height) * 100;

    if (connectorTool) {
      e.preventDefault();
      const snap = findNearestSnapPort(sx, sy);
      connDraft = {
        style: connectorTool,
        startElId: snap?.elId ?? '',
        startPort: snap?.port ?? 'right',
        x1: snap?.x ?? sx,
        y1: snap?.y ?? sy,
        endElId: '',
        endPort: 'left',
        x2: snap?.x ?? sx,
        y2: snap?.y ?? sy
      };
      window.addEventListener('pointermove', onConnectorDragMove);
      window.addEventListener('pointerup', onConnectorDragUp);
      return;
    }

    marquee = {
      startX: sx,
      startY: sy,
      curX: sx,
      curY: sy,
      additive: e.shiftKey,
      moved: false
    };
    window.addEventListener('pointermove', onMarqueeMove);
    window.addEventListener('pointerup', onMarqueeUp);
  }

  function onMarqueeMove(e: PointerEvent) {
    if (!marquee || !stageEl) return;
    const rect = stageEl.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const cx = ((e.clientX - rect.left) / rect.width) * 100;
    const cy = ((e.clientY - rect.top) / rect.height) * 100;
    const moved = marquee.moved || Math.abs(cx - marquee.startX) > 0.8 || Math.abs(cy - marquee.startY) > 0.8;
    marquee = { ...marquee, curX: cx, curY: cy, moved };
  }

  function onMarqueeUp() {
    window.removeEventListener('pointermove', onMarqueeMove);
    window.removeEventListener('pointerup', onMarqueeUp);
    if (!marquee) return;
    const m = marquee;
    marquee = null;
    if (!m.moved) return;
    suppressNextStageClick = true;
    const minX = Math.min(m.startX, m.curX);
    const maxX = Math.max(m.startX, m.curX);
    const minY = Math.min(m.startY, m.curY);
    const maxY = Math.max(m.startY, m.curY);
    const hitIds: string[] = [];
    for (const el of slide.elements ?? []) {
      if (el.locked || hiddenSet.has(el.id)) continue;
      const intersects = el.x < maxX && el.x + el.w > minX && el.y < maxY && el.y + el.h > minY;
      if (intersects) hitIds.push(el.id);
    }
    if (onMarqueeSelect) {
      onMarqueeSelect(hitIds, m.additive);
    } else if (hitIds.length > 0) {
      onSelect?.(hitIds[0], false);
    }
  }

  function computeSnappedMove(elId: string, x: number, y: number, w: number, h: number): { x: number; y: number } {
    const THRESH = 1.25;
    const GAP_THRESH = 1.0;
    let nx = x;
    let ny = y;
    let foundX: number | null = null;
    let foundY: number | null = null;
    const nextGuides: SpacingGuide[] = [];

    const siblings = (slide.elements ?? []).filter((sib) => sib.id !== elId && !hiddenSet.has(sib.id));
    const xTargets: number[] = [50];
    const yTargets: number[] = [50];
    for (const sib of siblings) {
      xTargets.push(sib.x, sib.x + sib.w / 2, sib.x + sib.w);
      yTargets.push(sib.y, sib.y + sib.h / 2, sib.y + sib.h);
    }

    const myXs = [
      { pos: x, offset: 0 },
      { pos: x + w / 2, offset: w / 2 },
      { pos: x + w, offset: w }
    ];
    for (const t of xTargets) {
      for (const m of myXs) {
        if (Math.abs(m.pos - t) <= THRESH) {
          nx = t - m.offset;
          foundX = t;
          break;
        }
      }
      if (foundX !== null) break;
    }

    const myYs = [
      { pos: y, offset: 0 },
      { pos: y + h / 2, offset: h / 2 },
      { pos: y + h, offset: h }
    ];
    for (const t of yTargets) {
      for (const m of myYs) {
        if (Math.abs(m.pos - t) <= THRESH) {
          ny = t - m.offset;
          foundY = t;
          break;
        }
      }
      if (foundY !== null) break;
    }

    // Equal-spacing smart guides across 3+ horizontally overlapping siblings (within 1.0%)
    const rowSibs = siblings
      .filter((s) => s.y < ny + h && s.y + s.h > ny)
      .sort((a, b) => a.x - b.x);
    if (rowSibs.length >= 2) {
      for (let i = 0; i < rowSibs.length - 1; i++) {
        const a = rowSibs[i];
        const b = rowSibs[i + 1];
        const gapAB = b.x - (a.x + a.w);
        if (gapAB < 0.5) continue;
        const midY = Math.max(0, Math.min(100, ny + h / 2));
        // Case 1: dragged is to the right of [a, b]
        const rightTarget = b.x + b.w + gapAB;
        if (Math.abs(nx - rightTarget) <= GAP_THRESH) {
          nx = rightTarget;
          const lbl = `${gapAB.toFixed(1)}%`;
          nextGuides.push(
            { axis: 'h', x1: a.x + a.w, y1: midY, x2: b.x, y2: midY, label: lbl },
            { axis: 'h', x1: b.x + b.w, y1: midY, x2: nx, y2: midY, label: lbl }
          );
          break;
        }
        // Case 2: dragged is to the left of [a, b]
        const leftTarget = a.x - gapAB - w;
        if (Math.abs(nx - leftTarget) <= GAP_THRESH) {
          nx = leftTarget;
          const lbl = `${gapAB.toFixed(1)}%`;
          nextGuides.push(
            { axis: 'h', x1: nx + w, y1: midY, x2: a.x, y2: midY, label: lbl },
            { axis: 'h', x1: a.x + a.w, y1: midY, x2: b.x, y2: midY, label: lbl }
          );
          break;
        }
        // Case 3: dragged is centered between [a, b]
        const freeSpace = b.x - (a.x + a.w) - w;
        if (freeSpace >= 1) {
          const halfGap = freeSpace / 2;
          const midTarget = a.x + a.w + halfGap;
          if (Math.abs(nx - midTarget) <= GAP_THRESH) {
            nx = midTarget;
            const lbl = `${halfGap.toFixed(1)}%`;
            nextGuides.push(
              { axis: 'h', x1: a.x + a.w, y1: midY, x2: nx, y2: midY, label: lbl },
              { axis: 'h', x1: nx + w, y1: midY, x2: b.x, y2: midY, label: lbl }
            );
            break;
          }
        }
      }
    }

    // Equal-spacing smart guides across 3+ vertically overlapping siblings (within 1.0%)
    const colSibs = siblings
      .filter((s) => s.x < nx + w && s.x + s.w > nx)
      .sort((a, b) => a.y - b.y);
    if (colSibs.length >= 2) {
      for (let i = 0; i < colSibs.length - 1; i++) {
        const a = colSibs[i];
        const b = colSibs[i + 1];
        const gapAB = b.y - (a.y + a.h);
        if (gapAB < 0.5) continue;
        const midX = Math.max(0, Math.min(100, nx + w / 2));
        const belowTarget = b.y + b.h + gapAB;
        if (Math.abs(ny - belowTarget) <= GAP_THRESH) {
          ny = belowTarget;
          const lbl = `${gapAB.toFixed(1)}%`;
          nextGuides.push(
            { axis: 'v', x1: midX, y1: a.y + a.h, x2: midX, y2: b.y, label: lbl },
            { axis: 'v', x1: midX, y1: b.y + b.h, x2: midX, y2: ny, label: lbl }
          );
          break;
        }
        const aboveTarget = a.y - gapAB - h;
        if (Math.abs(ny - aboveTarget) <= GAP_THRESH) {
          ny = aboveTarget;
          const lbl = `${gapAB.toFixed(1)}%`;
          nextGuides.push(
            { axis: 'v', x1: midX, y1: ny + h, x2: midX, y2: a.y, label: lbl },
            { axis: 'v', x1: midX, y1: a.y + a.h, x2: midX, y2: b.y, label: lbl }
          );
          break;
        }
        const freeSpace = b.y - (a.y + a.h) - h;
        if (freeSpace >= 1) {
          const halfGap = freeSpace / 2;
          const midTarget = a.y + a.h + halfGap;
          if (Math.abs(ny - midTarget) <= GAP_THRESH) {
            ny = midTarget;
            const lbl = `${halfGap.toFixed(1)}%`;
            nextGuides.push(
              { axis: 'v', x1: midX, y1: a.y + a.h, x2: midX, y2: ny, label: lbl },
              { axis: 'v', x1: midX, y1: ny + h, x2: midX, y2: b.y, label: lbl }
            );
            break;
          }
        }
      }
    }

    snapX = foundX;
    snapY = foundY;
    spacingGuides = nextGuides;
    return { x: Number(nx.toFixed(2)), y: Number(ny.toFixed(2)) };
  }

  function onPointerMove(e: PointerEvent) {
    if (!dragState || !stageEl) return;
    const rect = stageEl.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    const dxPct = ((e.clientX - dragState.startClientX) / rect.width) * 100;
    const dyPct = ((e.clientY - dragState.startClientY) / rect.height) * 100;
    if (Math.abs(dxPct) > 0.2 || Math.abs(dyPct) > 0.2) {
      dragState.moved = true;
    }

    if (dragState.mode === 'move') {
      // Shift + Drag: lock movement to the dominant horizontal or vertical axis
      let moveDx = dxPct;
      let moveDy = dyPct;
      if (e.shiftKey) {
        if (Math.abs(moveDx) >= Math.abs(moveDy)) moveDy = 0;
        else moveDx = 0;
      }
      const groupKeys = Object.keys(dragState.groupOrigins);
      if (groupKeys.length > 1 && onMoveGroup) {
        const nextMap: Record<string, { x: number; y: number }> = {};
        for (const id of groupKeys) {
          const orig = dragState.groupOrigins[id];
          nextMap[id] = {
            x: Number(Math.max(-120, Math.min(220, orig.x + moveDx)).toFixed(2)),
            y: Number(Math.max(-120, Math.min(220, orig.y + moveDy)).toFixed(2))
          };
        }
        onMoveGroup(nextMap, false);
        return;
      }
      const rawX = Math.max(-120, Math.min(220, dragState.origX + moveDx));
      const rawY = Math.max(-120, Math.min(220, dragState.origY + moveDy));
      const snapped = computeSnappedMove(dragState.elId, rawX, rawY, dragState.origW, dragState.origH);
      onUpdateElement?.(dragState.elId, { x: snapped.x, y: snapped.y }, false);
      return;
    }

    if (dragState.mode === 'rotate') {
      const angleRad = Math.atan2(e.clientY - dragState.centerPxY, e.clientX - dragState.centerPxX);
      let deg = Math.round((angleRad * 180) / Math.PI + 90);
      if (e.shiftKey) deg = Math.round(deg / 15) * 15;
      if (deg > 180) deg -= 360;
      if (deg < -180) deg += 360;
      onUpdateElement?.(dragState.elId, { rotation: deg }, false);
      return;
    }

    let x = dragState.origX;
    let y = dragState.origY;
    let w = dragState.origW;
    let h = dragState.origH;
    const m = dragState.mode;
    if (m.includes('e')) w = Math.max(4, Math.min(240, dragState.origW + dxPct));
    if (m.includes('s')) h = Math.max(4, Math.min(240, dragState.origH + dyPct));
    if (m.includes('w')) {
      const maxShift = dragState.origW - 4;
      const shift = Math.min(maxShift, Math.max(-120 - dragState.origX, dxPct));
      x = dragState.origX + shift;
      w = dragState.origW - shift;
    }
    if (m.includes('n')) {
      const maxShift = dragState.origH - 4;
      const shift = Math.min(maxShift, Math.max(-120 - dragState.origY, dyPct));
      y = dragState.origY + shift;
      h = dragState.origH - shift;
    }
    onUpdateElement?.(
      dragState.elId,
      {
        x: Number(x.toFixed(2)),
        y: Number(y.toFixed(2)),
        w: Number(w.toFixed(2)),
        h: Number(h.toFixed(2))
      },
      false
    );
  }

  function onPointerUp() {
    if (dragState) {
      if (dragState.moved) {
        if (Object.keys(dragState.groupOrigins).length > 1 && onMoveGroup) {
          onMoveGroup({}, true);
        } else {
          onUpdateElement?.(dragState.elId, {}, true);
        }
      }
      dragState = null;
    }
    snapX = null;
    snapY = null;
    spacingGuides = [];
    window.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('pointerup', onPointerUp);
  }

  function handleStageClick(e: MouseEvent) {
    if (readonly || mini) return;
    if (suppressNextStageClick) {
      suppressNextStageClick = false;
      return;
    }
    if (e.target === stageEl) {
      editingId = null;
      onSelect?.(null);
    }
  }

  function handleTableCellInput(el: SlideElement, rIdx: number, cIdx: number, val: string, commit = false) {
    const nextRows = (el.rows ?? []).map((row, ri) =>
      ri === rIdx ? row.map((cell, ci) => (ci === cIdx ? val : cell)) : [...row]
    );
    onUpdateElement?.(el.id, { rows: nextRows }, commit);
  }

  function mutateTableQuick(el: SlideElement, op: 'addRow' | 'delRow' | 'addCol' | 'delCol') {
    const cur = (el.rows ?? [['Col 1', 'Col 2'], ['', '']]).map((r) => [...r]);
    if (op === 'addRow') {
      if (cur.length >= 16) return;
      cur.push(Array(Math.max(1, cur[0]?.length ?? 2)).fill(''));
    } else if (op === 'delRow') {
      if (cur.length <= 2) return;
      cur.pop();
    } else if (op === 'addCol') {
      if ((cur[0]?.length ?? 0) >= 10) return;
      cur.forEach((r, i) => r.push(i === 0 ? `Col ${r.length + 1}` : ''));
    } else if (op === 'delCol') {
      if ((cur[0]?.length ?? 0) <= 2) return;
      cur.forEach((r) => r.pop());
    }
    onUpdateElement?.(el.id, { rows: cur }, true);
  }

  // Pure-SVG Pie / Donut slice arc path helper
  function pieSlicePath(cx: number, cy: number, r: number, startAngle: number, endAngle: number): string {
    const x1 = cx + r * Math.cos(startAngle);
    const y1 = cy + r * Math.sin(startAngle);
    const x2 = cx + r * Math.cos(endAngle);
    const y2 = cy + r * Math.sin(endAngle);
    const largeArc = endAngle - startAngle > Math.PI ? 1 : 0;
    return `M ${cx} ${cy} L ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${x2.toFixed(2)} ${y2.toFixed(2)} Z`;
  }

  function buildPieSlices(el: SlideElement): Array<{ path: string; color: string; label: string; pct: number }> {
    const vals = (el.values ?? []).map((v) => Math.max(0, Number(v) || 0));
    const labels = el.labels ?? [];
    const total = vals.reduce((a, b) => a + b, 0) || 1;
    let angle = -Math.PI / 2;
    return vals.map((v, i) => {
      const sweep = Math.min(Math.PI * 1.999, (v / total) * Math.PI * 2);
      const path = pieSlicePath(110, 100, 74, angle, angle + sweep);
      angle += sweep;
      return {
        path,
        color: CHART_PALETTE[i % CHART_PALETTE.length],
        label: labels[i] ?? `S${i + 1}`,
        pct: Math.round((v / total) * 100)
      };
    });
  }

  // Render lines with optional bullet prefixes AND underlined grammar spans so hovering works on bulleted slides too!
  function buildAnnotatedLines(
    text: string,
    findings: GrammarFinding[],
    bullets: boolean
  ): Array<{ prefix: string; parts: Array<{ text: string; finding: GrammarFinding | null }> }> {
    const rawLines = (text || '').split('\n');
    const sorted = [...(findings || [])].sort((a, b) => a.start - b.start);
    let offset = 0;

    return rawLines.map((line) => {
      const lineStart = offset;
      const lineEnd = offset + line.length;
      offset = lineEnd + 1; // +1 for '\n'

      const trimmed = line.trim();
      const prefix =
        bullets && trimmed && !trimmed.startsWith('•') && !trimmed.startsWith('-') ? '• ' : '';

      const lineFindings = sorted.filter((f) => f.start < lineEnd && f.end > lineStart);
      if (lineFindings.length === 0) {
        return { prefix, parts: [{ text: line || '\u00a0', finding: null }] };
      }

      const parts: Array<{ text: string; finding: GrammarFinding | null }> = [];
      let cursor = lineStart;
      for (const f of lineFindings) {
        const s = Math.max(lineStart, f.start);
        const e = Math.min(lineEnd, f.end);
        if (s < cursor) continue;
        if (s > cursor) {
          parts.push({ text: text.slice(cursor, s), finding: null });
        }
        parts.push({ text: text.slice(s, e), finding: f });
        cursor = e;
      }
      if (cursor < lineEnd) {
        parts.push({ text: text.slice(cursor, lineEnd), finding: null });
      }
      return { prefix, parts };
    });
  }

  onMount(() => {
    if (mini) {
      stageWidth = 168;
      return;
    }
    if (stageEl && typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver((entries) => {
        const w = entries[0]?.contentRect?.width;
        if (w && w > 0) stageWidth = w;
      });
      ro.observe(stageEl);
      stageWidth = stageEl.clientWidth || 960;
    }
  });

  onDestroy(() => {
    ro?.disconnect();
    window.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('pointerup', onPointerUp);
    window.removeEventListener('pointermove', onMarqueeMove);
    window.removeEventListener('pointerup', onMarqueeUp);
    window.removeEventListener('pointermove', onConnectorDragMove);
    window.removeEventListener('pointerup', onConnectorDragUp);
  });
</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
  bind:this={stageEl}
  class="slide-stage"
  class:is-mini={mini}
  class:is-readonly={readonly}
  style={stageBgStyle}
  onpointerdown={startMarquee}
  onclick={handleStageClick}
>
  <!-- Magnetic Snap Guides -->
  {#if !readonly && !mini && snapX !== null}
    <div class="snap-guide-v" style="left: {snapX}%;"></div>
  {/if}
  {#if !readonly && !mini && snapY !== null}
    <div class="snap-guide-h" style="top: {snapY}%;"></div>
  {/if}

  <!-- Equal-Spacing Smart Guides -->
  {#if !readonly && !mini && spacingGuides.length > 0}
    {#each spacingGuides as g, gi (gi)}
      {#if g.axis === 'h'}
        <div
          class="space-guide-h"
          style="left: {Math.min(g.x1, g.x2)}%; top: {g.y1}%; width: {Math.max(0.5, Math.abs(g.x2 - g.x1))}%;"
        >
          <span class="sg-pill">{g.label}</span>
        </div>
      {:else}
        <div
          class="space-guide-v"
          style="left: {g.x1}%; top: {Math.min(g.y1, g.y2)}%; height: {Math.max(0.5, Math.abs(g.y2 - g.y1))}%;"
        >
          <span class="sg-pill">{g.label}</span>
        </div>
      {/if}
    {/each}
  {/if}

  <!-- Marquee (Rubber-Band) Multi-Select Box -->
  {#if marquee && marquee.moved}
    <div
      class="marquee-box"
      style="
        left: {Math.min(marquee.startX, marquee.curX)}%;
        top: {Math.min(marquee.startY, marquee.curY)}%;
        width: {Math.abs(marquee.curX - marquee.startX)}%;
        height: {Math.abs(marquee.curY - marquee.startY)}%;
      "
    ></div>
  {/if}

  <!-- Live Slide Master Layer (Accent Bar + Corner Logo rendered behind all slide elements) -->
  {#if showMasterGraphics}
    {#if resolvedMaster.accent_bar_position !== 'none'}
      <div
        class="master-accent-bar pos-{resolvedMaster.accent_bar_position}"
        style="
          background: {masterAccentColor};
          {resolvedMaster.accent_bar_position === 'left'
            ? `width: ${Math.max(2, Math.round(resolvedMaster.accent_bar_thickness_px * scaleFactor))}px;`
            : `height: ${Math.max(2, Math.round(resolvedMaster.accent_bar_thickness_px * scaleFactor))}px;`}
        "
        aria-hidden="true"
      ></div>
    {/if}
    {#if masterLogoSafe}
      <img
        src={resolvedMaster.logo_url}
        alt="Slide master logo"
        class="master-corner-logo pos-{resolvedMaster.logo_position}"
        style="height: {Math.max(8, Math.round(resolvedMaster.logo_height_px * scaleFactor))}px;"
      />
    {/if}
  {/if}
  {#if masterMode && !mini && !readonly}
    <div class="master-mode-badge no-print" aria-hidden="true">SLIDE MASTER</div>
  {/if}

  {#each nonConnectorElements as el (el.id)}
    {#if !hiddenSet.has(el.id)}
    {@const isSel = !readonly && !mini && activeSelectionSet.has(el.id)}
    {@const isSingleSel = isSel && activeSelectionSet.size === 1}
    {@const isEditing = isSingleSel && editingId === el.id}
    {@const elFindings = !readonly && !mini ? (findingsByElement[el.id] ?? []) : []}
    {@const animOrder = el.anim_order ?? 0}
    {@const animKind = el.anim ?? 'none'}
    {@const isBuildHidden = revealStep !== null && animOrder > 0 && revealStep < animOrder}
    {@const isBuildRevealed = revealStep !== null && animOrder > 0 && revealStep >= animOrder && animKind !== 'none'}
    <div
      class="slide-el"
      class:selected={isSel}
      class:locked={el.locked}
      class:has-shadow={Boolean(el.shadow)}
      class:build-hidden={isBuildHidden}
      class:anim-fade_in={isBuildRevealed && animKind === 'fade_in'}
      class:anim-fly_up={isBuildRevealed && animKind === 'fly_up'}
      class:anim-zoom_in={isBuildRevealed && animKind === 'zoom_in'}
      style="
        left: {el.x}%;
        top: {el.y}%;
        width: {el.w}%;
        height: {el.h}%;
        z-index: {el.z ?? 1};
        opacity: {isBuildHidden ? 0 : (el.opacity ?? 1)};
        transform: rotate({el.rotation ?? 0}deg) scaleX({el.flip_h ? -1 : 1}) scaleY({el.flip_v ? -1 : 1});
      "
      onpointerdown={(e) => startDrag(e, el, 'move')}
      ondblclick={(e) => {
        if (readonly || mini || el.locked) return;
        e.stopPropagation();
        if (el.kind === 'text' || el.kind === 'shape') {
          editingId = el.id;
        }
      }}
    >
      {#if !readonly && !mini && animOrder > 0}
        <span class="anim-badge" title="Build order step {animOrder}">{animOrder}</span>
      {/if}

      {#if isSingleSel && !isEditing}
        <div
          class="el-mini-tb"
          class:flip-top={el.y + el.h > 84}
          onpointerdown={(e) => e.stopPropagation()}
        >
          {#if el.kind === 'text'}
            <button type="button" class="mtb-btn" title="Bold" onclick={() => onUpdateElement?.(el.id, { bold: !el.bold }, true)}><strong>B</strong></button>
            <button type="button" class="mtb-btn" title="Italic" onclick={() => onUpdateElement?.(el.id, { italic: !el.italic }, true)}><em>I</em></button>
            <button type="button" class="mtb-btn" title="Smaller text" onclick={() => onUpdateElement?.(el.id, { font_size: Math.max(10, (el.font_size || 20) - 2) }, true)}>A−</button>
            <button type="button" class="mtb-btn" title="Larger text" onclick={() => onUpdateElement?.(el.id, { font_size: Math.min(84, (el.font_size || 20) + 2) }, true)}>A+</button>
          {:else if el.kind === 'table'}
            <button type="button" class="mtb-btn" title="Add Row" onclick={() => mutateTableQuick(el, 'addRow')}>+R</button>
            <button type="button" class="mtb-btn" title="Remove Row" onclick={() => mutateTableQuick(el, 'delRow')}>−R</button>
            <button type="button" class="mtb-btn" title="Add Column" onclick={() => mutateTableQuick(el, 'addCol')}>+C</button>
            <button type="button" class="mtb-btn" title="Remove Column" onclick={() => mutateTableQuick(el, 'delCol')}>−C</button>
          {/if}
          <button type="button" class="mtb-btn" title="Duplicate (Ctrl+D)" onclick={() => onQuickAction?.('duplicate', el.id)}>⧉</button>
          <button type="button" class="mtb-btn" title="Bring to front" onclick={() => onQuickAction?.('front', el.id)}>↑</button>
          <button type="button" class="mtb-btn del" title="Delete" onclick={() => onQuickAction?.('delete', el.id)}>×</button>
        </div>
      {/if}
      {#if el.kind === 'text'}
        {#if isEditing}
          <textarea
            class="el-textarea"
            value={el.text ?? ''}
            style="
              font-family: {sanitizeFontFamily(el.font_family)};
              font-size: {Math.max(8, Math.round((el.font_size || 20) * scaleFactor))}px;
              line-height: {el.line_height || 1.28};
              font-weight: {el.bold ? 700 : 400};
              font-style: {el.italic ? 'italic' : 'normal'};
              text-decoration: {el.underline ? 'underline' : 'none'};
              color: {resolveTextColor(el)};
              background: {sanitizeCssColor(el.bg_color, 'transparent')};
              text-align: {el.align || 'left'};
            "
            onpointerdown={(e) => e.stopPropagation()}
            oninput={(e) =>
              onUpdateElement?.(el.id, { text: (e.currentTarget as HTMLTextAreaElement).value }, false)}
            onblur={() => {
              editingId = null;
              onUpdateElement?.(el.id, {}, true);
            }}
          ></textarea>
        {:else}
          <div
            class="el-text-view"
            class:is-code-block={el.role === 'code'}
            style="
              font-family: {sanitizeFontFamily(el.font_family)};
              font-size: {computeDisplayFontPx(el)}px;
              line-height: {el.line_height || 1.28};
              font-weight: {el.bold ? 700 : 400};
              font-style: {el.italic ? 'italic' : 'normal'};
              text-decoration: {el.underline ? 'underline' : 'none'};
              color: {resolveTextColor(el)};
              background: {sanitizeCssColor(el.bg_color, 'transparent')};
              text-align: {el.align || 'left'};
            "
          >
            {#if elFindings.length > 0}
              {#each buildAnnotatedLines(el.text || '', elFindings, Boolean(el.bullets)) as lineObj}
                <div class="el-text-line">
                  {#if lineObj.prefix}{lineObj.prefix}{/if}{#each lineObj.parts as part}{#if part.finding}<span
                        class="slide-gram-hit"
                        style="text-decoration-color: {part.finding.color};"
                        onmouseenter={(e) => {
                          const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
                          onHoverFinding?.({ elementId: el.id, finding: part.finding!, rect });
                        }}
                      >{part.text}</span>{:else}{part.text}{/if}{/each}
                </div>
              {/each}
            {:else}
              {#each formatDisplayLines(el) as line}
                <div class="el-text-line">{line || '\u00a0'}</div>
              {/each}
            {/if}
          </div>
        {/if}
      {:else if el.kind === 'image'}
        {#if el.filename}
          {@const shapeClip = resolveImageClipPath(el)}
          {@const imgFilter = resolveImageFilter(el)}
          <img
            src={assetUrl(el)}
            alt={el.alt_text || el.filename}
            class="el-img"
            style="
              object-fit: {el.fit || 'contain'};
              border-radius: {shapeClip ? '0px' : `${Math.round((el.radius || 0) * scaleFactor)}px`};
              {shapeClip ? `clip-path: ${shapeClip};` : ''}
              {imgFilter !== 'none' ? `filter: ${imgFilter};` : ''}
            "
            draggable="false"
          />
        {:else}
          <div class="el-img-empty" style="color: {theme.muted};">Image Placeholder</div>
        {/if}
      {:else if el.kind === 'shape'}
        {@const iconDef = getOfflineIcon(el.icon_id)}
        {@const shapeFill = sanitizeCssColor(el.fill, sanitizeCssColor(theme.surface, '#1E3A5F'))}
        {@const shapeStroke = sanitizeCssColor(el.stroke, sanitizeCssColor(theme.accent, '#FF7A3D'))}
        {@const shapeStrokeW = el.stroke_width ?? 2}
        {@const shapeRadius = Math.max(0, Math.min(54, el.radius ?? 16))}
        {@const shapeInk = sanitizeCssColor(el.text_color, contrastInkForHex(shapeFill))}
        <div class="el-shape-wrap">
          {#if iconDef}
            <svg
              class="el-shape-svg is-icon-svg"
              viewBox="0 0 24 24"
              preserveAspectRatio="xMidYMid meet"
              fill="none"
              stroke={shapeStroke}
              stroke-width={Math.max(1.5, Math.min(3.2, shapeStrokeW))}
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              {@html iconDef.body}
            </svg>
          {:else}
          <svg class="el-shape-svg" viewBox="0 0 200 120" preserveAspectRatio="none" shape-rendering="geometricPrecision">
            {#if el.shape_kind === 'circle'}
              <ellipse
                cx="100"
                cy="60"
                rx="95"
                ry="55"
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'rect'}
              <rect
                x="3"
                y="3"
                width="194"
                height="114"
                rx={el.radius ? shapeRadius : 2}
                ry={el.radius ? shapeRadius : 2}
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'line'}
              <line
                x1="4"
                y1="60"
                x2="196"
                y2="60"
                stroke={el.fill || shapeStroke}
                stroke-width={Math.max(3, shapeStrokeW * 1.8)}
                stroke-linecap="round"
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'arrow'}
              <polygon
                points="6,36 132,36 132,12 194,60 132,108 132,84 6,84"
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                stroke-linejoin="round"
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'callout'}
              <path
                d="M14,8 H186 Q194,8 194,16 V80 Q194,88 186,88 H66 L36,114 L42,88 H14 Q6,88 6,80 V16 Q6,8 14,8 Z"
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                stroke-linejoin="round"
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'triangle'}
              <polygon
                points="100,6 194,114 6,114"
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                stroke-linejoin="round"
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'diamond'}
              <polygon
                points="100,6 194,60 100,114 6,60"
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                stroke-linejoin="round"
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'star'}
              <polygon
                points="100,6 124,42 168,46 136,74 146,114 100,92 54,114 64,74 32,46 76,42"
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                stroke-linejoin="round"
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'badge'}
              <rect
                x="4"
                y="12"
                width="192"
                height="96"
                rx="48"
                ry="48"
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                vector-effect="non-scaling-stroke"
              />
            {:else if el.shape_kind === 'custom_svg'}
              {@const mPaths = safeSvgPaths(el)}
              {@const mOp = el.merge_op || 'union'}
              {#if mPaths.length > 0}
                {#if mOp === 'combine'}
                  <path
                    d={mPaths.map((p) => p.d).join(' ')}
                    fill={shapeFill}
                    fill-rule="evenodd"
                    stroke={shapeStroke}
                    stroke-width={shapeStrokeW}
                    stroke-linejoin="round"
                    vector-effect="non-scaling-stroke"
                  />
                {:else if mOp === 'subtract' && mPaths.length >= 2}
                  <defs>
                    <mask id="submask_{el.id}">
                      <rect x="0" y="0" width="200" height="120" fill="#ffffff" />
                      {#each mPaths.slice(1) as sp}
                        <path d={sp.d} fill="#000000" />
                      {/each}
                    </mask>
                  </defs>
                  <path
                    d={mPaths[0].d}
                    fill={shapeFill}
                    stroke={shapeStroke}
                    stroke-width={shapeStrokeW}
                    mask="url(#submask_{el.id})"
                    vector-effect="non-scaling-stroke"
                  />
                {:else if mOp === 'intersect' && mPaths.length >= 2}
                  <defs>
                    <clipPath id="intclip_{el.id}">
                      <path d={mPaths[1].d} />
                    </clipPath>
                  </defs>
                  <path
                    d={mPaths[0].d}
                    fill={shapeFill}
                    stroke={shapeStroke}
                    stroke-width={shapeStrokeW}
                    clip-path="url(#intclip_{el.id})"
                    vector-effect="non-scaling-stroke"
                  />
                {:else}
                  {#each mPaths as mp}
                    <path
                      d={mp.d}
                      fill={shapeFill}
                      stroke={shapeStroke}
                      stroke-width={shapeStrokeW}
                      stroke-linejoin="round"
                      vector-effect="non-scaling-stroke"
                    />
                  {/each}
                {/if}
              {/if}
            {:else}
              <rect
                x="3"
                y="3"
                width="194"
                height="114"
                rx={shapeRadius}
                ry={shapeRadius}
                fill={shapeFill}
                stroke={shapeStroke}
                stroke-width={shapeStrokeW}
                vector-effect="non-scaling-stroke"
              />
            {/if}
          </svg>
          {/if}
          {#if isEditing}
            <input
              type="text"
              class="shape-label-input"
              value={el.text ?? ''}
              style="color: {shapeInk}; font-size: {Math.max(8, Math.round((el.font_size || 16) * scaleFactor))}px;"
              onpointerdown={(e) => e.stopPropagation()}
              oninput={(e) =>
                onUpdateElement?.(el.id, { text: (e.currentTarget as HTMLInputElement).value }, false)}
              onblur={() => {
                editingId = null;
                onUpdateElement?.(el.id, {}, true);
              }}
            />
          {:else if el.text}
            <div
              class="shape-label"
              style="color: {shapeInk}; font-size: {Math.max(7, Math.round((el.font_size || 16) * scaleFactor))}px;"
            >
              {el.text}
            </div>
          {/if}
        </div>
      {:else if el.kind === 'table'}
        {@const hdrBg = sanitizeCssColor(el.accent_color, sanitizeCssColor(theme.accent, '#FF7A3D'))}
        {@const hdrInk = contrastInkForHex(hdrBg)}
        <div class="el-table-wrap">
          <table class="el-table" style="font-size: {Math.max(6, Math.round(13 * scaleFactor))}px; color: {theme.ink};">
            <tbody>
              {#each el.rows ?? [] as row, rIdx}
                <tr>
                  {#each row as cell, cIdx}
                    {#if rIdx === 0 && el.header_row !== false}
                      <th style="background: {hdrBg}; color: {hdrInk};">
                        {#if !readonly && !mini && !el.locked}
                          <input
                            type="text"
                            class="tbl-cell-input is-head"
                            style="color: {hdrInk};"
                            value={cell}
                            onpointerdown={(e) => {
                              e.stopPropagation();
                              if (!isSel) onSelect?.(el.id, false);
                            }}
                            oninput={(e) =>
                              handleTableCellInput(el, rIdx, cIdx, (e.currentTarget as HTMLInputElement).value, false)}
                            onblur={(e) =>
                              handleTableCellInput(el, rIdx, cIdx, (e.currentTarget as HTMLInputElement).value, true)}
                          />
                        {:else}
                          {cell}
                        {/if}
                      </th>
                    {:else}
                      <td style="background: {rIdx % 2 === 0 ? 'rgba(128,128,128,0.08)' : 'rgba(128,128,128,0.16)'};">
                        {#if !readonly && !mini && !el.locked}
                          <input
                            type="text"
                            class="tbl-cell-input"
                            style="color: {theme.ink};"
                            value={cell}
                            onpointerdown={(e) => {
                              e.stopPropagation();
                              if (!isSel) onSelect?.(el.id, false);
                            }}
                            oninput={(e) =>
                              handleTableCellInput(el, rIdx, cIdx, (e.currentTarget as HTMLInputElement).value, false)}
                            onblur={(e) =>
                              handleTableCellInput(el, rIdx, cIdx, (e.currentTarget as HTMLInputElement).value, true)}
                          />
                        {:else}
                          {cell}
                        {/if}
                      </td>
                    {/if}
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {:else if el.kind === 'chart'}
        {@const labels = el.labels ?? ['Q1', 'Q2', 'Q3', 'Q4']}
        {@const values = el.values ?? [20, 40, 60, 80]}
        {@const numValues = values.map((v) => Number(v) || 0)}
        {@const minVal = Math.min(0, ...numValues)}
        {@const maxVal = Math.max(0, ...numValues)}
        {@const span = Math.max(1, maxVal - minVal)}
        {@const zeroY = 160 - ((0 - minVal) / span) * 126}
        <div class="el-chart-wrap" style="background: {theme.surface}; color: {theme.ink};">
          {#if el.title}
            <div class="chart-title" style="font-size: {Math.max(6, Math.round(13 * scaleFactor))}px;">
              {el.title}
            </div>
          {/if}
          <svg class="chart-svg" viewBox="0 0 340 200" preserveAspectRatio="xMidYMid meet">
            {#if el.chart_type === 'pie' || el.chart_type === 'donut'}
              {@const slices = buildPieSlices(el)}
              {#each slices as sl}
                <path d={sl.path} fill={sl.color} stroke={theme.surface} stroke-width="2" />
              {/each}
              {#if el.chart_type === 'donut'}
                <circle cx="110" cy="100" r="38" fill={theme.surface} />
              {/if}
              {#each slices as sl, idx}
                <rect x="206" y={28 + idx * 24} width="12" height="12" rx="3" fill={sl.color} />
                <text x="224" y={38 + idx * 24} fill={theme.ink} font-size="12">
                  {sl.label} ({sl.pct}%)
                </text>
              {/each}
            {:else if el.chart_type === 'line'}
              <line x1="36" y1={zeroY} x2="320" y2={zeroY} stroke={theme.muted} stroke-opacity="0.45" />
              <line x1="36" y1="22" x2="36" y2="168" stroke={theme.muted} stroke-opacity="0.4" />
              {@const pts = numValues
                .map((nv, i) => {
                  const x = 52 + (i * 252) / Math.max(1, numValues.length - 1);
                  const y = 160 - ((nv - minVal) / span) * 126;
                  return `${x.toFixed(1)},${y.toFixed(1)}`;
                })
                .join(' ')}
              <polyline fill="none" stroke={el.color || theme.accent} stroke-width="3.5" points={pts} />
              {#each numValues as nv, i}
                {@const cx = 52 + (i * 252) / Math.max(1, numValues.length - 1)}
                {@const cy = 160 - ((nv - minVal) / span) * 126}
                <circle {cx} {cy} r="5" fill={el.color || theme.accent} stroke="#fff" stroke-width="1.5" />
                <text x={cx} y={nv >= 0 ? cy - 10 : cy + 16} text-anchor="middle" fill={theme.ink} font-size="11">{values[i]}</text>
                <text x={cx} y="186" text-anchor="middle" fill={theme.muted} font-size="11">
                  {labels[i] ?? ''}
                </text>
              {/each}
            {:else}
              <!-- Bar Chart (supports positive and negative values cleanly around zero baseline) -->
              <line x1="34" y1={zeroY} x2="322" y2={zeroY} stroke={theme.muted} stroke-opacity="0.5" />
              {#each numValues as nv, i}
                {@const slotW = 276 / Math.max(1, numValues.length)}
                {@const barW = Math.min(46, slotW * 0.62)}
                {@const valY = 160 - ((nv - minVal) / span) * 126}
                {@const barH = Math.max(3, Math.abs(zeroY - valY))}
                {@const bx = 42 + i * slotW + (slotW - barW) / 2}
                {@const by = nv >= 0 ? valY : zeroY}
                <rect
                  x={bx}
                  y={by}
                  width={barW}
                  height={barH}
                  rx="4"
                  fill={i === numValues.length - 1 ? el.color || theme.accent : CHART_PALETTE[i % CHART_PALETTE.length]}
                />
                <text
                  x={bx + barW / 2}
                  y={nv >= 0 ? by - 6 : by + barH + 12}
                  text-anchor="middle"
                  fill={theme.ink}
                  font-size="11"
                >{values[i]}</text>
                <text x={bx + barW / 2} y="186" text-anchor="middle" fill={theme.muted} font-size="11">
                  {labels[i] ?? ''}
                </text>
              {/each}
            {/if}
          </svg>
        </div>
      {/if}

      <!-- 8 Resize Handles + Rotation Handle when Single Selected -->
      {#if isSingleSel && !el.locked && !showAnchorPorts}
        <div
          class="rot-handle"
          title="Drag to rotate (Shift = 15° snap)"
          onpointerdown={(e) => startDrag(e, el, 'rotate')}
        ></div>
        <div class="rz-handle nw" onpointerdown={(e) => startDrag(e, el, 'nw')}></div>
        <div class="rz-handle n" onpointerdown={(e) => startDrag(e, el, 'n')}></div>
        <div class="rz-handle ne" onpointerdown={(e) => startDrag(e, el, 'ne')}></div>
        <div class="rz-handle e" onpointerdown={(e) => startDrag(e, el, 'e')}></div>
        <div class="rz-handle se" onpointerdown={(e) => startDrag(e, el, 'se')}></div>
        <div class="rz-handle s" onpointerdown={(e) => startDrag(e, el, 's')}></div>
        <div class="rz-handle sw" onpointerdown={(e) => startDrag(e, el, 'sw')}></div>
        <div class="rz-handle w" onpointerdown={(e) => startDrag(e, el, 'w')}></div>
      {/if}

      <!-- Smart Connector Anchor Ports (Top / Right / Bottom / Left) -->
      {#if showAnchorPorts && el.kind !== 'connector'}
        {#each PORTS as port}
          <button
            type="button"
            class="conn-port port-{port}"
            class:snapped={connDraft?.endElId === el.id && connDraft?.endPort === port}
            title="Drag from {port} port to connect"
            aria-label="{port} connector port"
            onpointerdown={(e) => startConnectorFromPort(el, port, e)}
          ></button>
        {/each}
      {/if}
    </div>
    {/if}
  {/each}

  <!-- Smart Connectors SVG Layer (Auto-Updates Live When Connected Shapes Drag or Resize) -->
  {#if connectorElements.length > 0 || connDraft}
    <svg class="connectors-svg" viewBox="0 0 {SVG_W} {SVG_H}" preserveAspectRatio="none">
      {#each connectorElements as conn (conn.id)}
        {#if !hiddenSet.has(conn.id)}
          {@const isHiddenByStep = readonly && revealStep !== null && (conn.anim_order ?? 0) > 0 && (conn.anim_order ?? 0) > revealStep}
          {#if !isHiddenByStep}
            {@const pts = resolveConnectorEndpoints(conn)}
            {@const style = (conn.connector_style || 'straight') as ConnectorStyle}
            {@const pathInfo = buildConnectorSvgPath(pts.x1, pts.y1, pts.x2, pts.y2, style, pts.startPort, pts.endPort)}
            {@const strokeCol = sanitizeCssColor(conn.stroke, sanitizeCssColor(theme.accent, '#FF7A3D'))}
            {@const strokeW = Math.max(1.5, conn.stroke_width ?? 3)}
            {@const isSelConn = !readonly && !mini && activeSelectionSet.has(conn.id)}
            {@const ex = (pts.x2 / 100) * SVG_W}
            {@const ey = (pts.y2 / 100) * SVG_H}
            {@const sx = (pts.x1 / 100) * SVG_W}
            {@const sy = (pts.y1 / 100) * SVG_H}
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <g
              class="conn-group"
              class:is-selected={isSelConn}
              style="opacity: {conn.opacity ?? 1};"
              onpointerdown={(e) => {
                if (readonly || mini) return;
                e.stopPropagation();
                onSelect?.(conn.id, e.shiftKey);
              }}
            >
              <!-- Wide transparent hit area for effortless clicking -->
              <path
                d={pathInfo.d}
                fill="none"
                stroke="transparent"
                stroke-width="18"
                class="conn-hit"
              />
              {#if isSelConn}
                <path
                  d={pathInfo.d}
                  fill="none"
                  stroke="#38BDF8"
                  stroke-width={strokeW + 5}
                  stroke-opacity="0.35"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              {/if}
              <path
                d={pathInfo.d}
                fill="none"
                stroke={strokeCol}
                stroke-width={strokeW}
                stroke-dasharray={conn.dashed ? '9 6' : undefined}
                stroke-linecap="round"
                stroke-linejoin="round"
              />
              {#if conn.arrow_end !== false}
                <polygon
                  points="0,0 -13,-6.5 -10,0 -13,6.5"
                  fill={strokeCol}
                  transform="translate({ex.toFixed(1)}, {ey.toFixed(1)}) rotate({pathInfo.endAngleDeg.toFixed(1)})"
                />
              {/if}
              {#if conn.arrow_start}
                <polygon
                  points="0,0 -13,-6.5 -10,0 -13,6.5"
                  fill={strokeCol}
                  transform="translate({sx.toFixed(1)}, {sy.toFixed(1)}) rotate({pathInfo.startAngleDeg.toFixed(1)})"
                />
              {/if}
            </g>
          {/if}
        {/if}
      {/each}

      {#if connDraft}
        {@const draftInfo = buildConnectorSvgPath(connDraft.x1, connDraft.y1, connDraft.x2, connDraft.y2, connDraft.style, connDraft.startPort, connDraft.endPort)}
        {@const dx2 = (connDraft.x2 / 100) * SVG_W}
        {@const dy2 = (connDraft.y2 / 100) * SVG_H}
        <path
          d={draftInfo.d}
          fill="none"
          stroke={theme.accent || '#FF7A3D'}
          stroke-width="3"
          stroke-dasharray="6 4"
          stroke-linecap="round"
        />
        <polygon
          points="0,0 -13,-6.5 -10,0 -13,6.5"
          fill={theme.accent || '#FF7A3D'}
          transform="translate({dx2.toFixed(1)}, {dy2.toFixed(1)}) rotate({draftInfo.endAngleDeg.toFixed(1)})"
        />
      {/if}
    </svg>

    <!-- Draggable Start/End Snap Handles for Selected Connector -->
    {#if !readonly && !mini}
      {#each connectorElements as conn (conn.id)}
        {#if selectedId === conn.id && !conn.locked}
          {@const pts = resolveConnectorEndpoints(conn)}
          <button
            type="button"
            class="conn-end-handle"
            class:attached={Boolean(conn.start_el_id)}
            style="left: {pts.x1}%; top: {pts.y1}%;"
            title={conn.start_el_id ? 'Snapped start — drag to re-attach' : 'Drag start point to snap to a shape'}
            onpointerdown={(e) => startConnectorEndpointDrag(conn, 'start', e)}
          ></button>
          <button
            type="button"
            class="conn-end-handle"
            class:attached={Boolean(conn.end_el_id)}
            style="left: {pts.x2}%; top: {pts.y2}%;"
            title={conn.end_el_id ? 'Snapped end — drag to re-attach' : 'Drag end point to snap to a shape'}
            onpointerdown={(e) => startConnectorEndpointDrag(conn, 'end', e)}
          ></button>
        {/if}
      {/each}
    {/if}
  {/if}

  <!-- PowerPoint-Grade Dynamic 3-Zone Header & Footer (Double-Click Top/Bottom Margin to Edit In-Place) -->
  {#if !readonly && !mini}
    <!-- Top Header Double-Click Margin Zone -->
    {#if hfInlineBand === 'header'}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="slide-hf-inline-editor is-header"
        style="top: {resolvedMaster.header_y_pct}%; font-family: {hfFontCss}; color: {hfColor}; font-size: {Math.max(9, Math.round(effectiveHf.font_size * scaleFactor))}px;"
        onpointerdown={(e) => e.stopPropagation()}
      >
        <input
          type="text"
          class="shf-in-inp left"
          data-shf="header_left"
          placeholder="Header Left ({'{section}'})"
          value={effectiveHf.header_left}
          oninput={(e) => onUpdateHeaderFooterZone?.('header_left', (e.currentTarget as HTMLInputElement).value)}
          onkeydown={(e) => {
            if (e.key === 'Escape' || e.key === 'Enter') {
              e.preventDefault();
              hfInlineBand = null;
            }
          }}
        />
        <input
          type="text"
          class="shf-in-inp center"
          data-shf="header_center"
          placeholder="Header Center"
          value={effectiveHf.header_center}
          oninput={(e) => onUpdateHeaderFooterZone?.('header_center', (e.currentTarget as HTMLInputElement).value)}
          onkeydown={(e) => {
            if (e.key === 'Escape' || e.key === 'Enter') {
              e.preventDefault();
              hfInlineBand = null;
            }
          }}
        />
        <input
          type="text"
          class="shf-in-inp right"
          data-shf="header_right"
          placeholder="Header Right ({'{title}'})"
          value={effectiveHf.header_right}
          oninput={(e) => onUpdateHeaderFooterZone?.('header_right', (e.currentTarget as HTMLInputElement).value)}
          onkeydown={(e) => {
            if (e.key === 'Escape' || e.key === 'Enter') {
              e.preventDefault();
              hfInlineBand = null;
            }
          }}
        />
        <button
          type="button"
          class="shf-in-btn"
          title="Header & Footer Options"
          onclick={() => {
            hfInlineBand = null;
            onOpenHeaderFooterModal?.();
          }}
        >⚙</button>
        <button type="button" class="shf-in-btn done" title="Done (Esc)" onclick={() => (hfInlineBand = null)}>✓</button>
      </div>
    {:else}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="slide-hf-band is-header is-editable"
        class:has-divider={effectiveHf.header_divider && !resolvedHf.suppressed}
        class:is-master-guide={masterMode}
        style="top: {resolvedMaster.header_y_pct}%; color: {hfColor}; opacity: {resolvedHf.suppressed ? 0.35 : effectiveHf.opacity}; font-family: {hfFontCss}; font-size: {Math.max(6, Math.round(effectiveHf.font_size * scaleFactor))}px;"
        title="Double-click to edit slide header"
        ondblclick={(e) => {
          e.stopPropagation();
          const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
          const rel = (e.clientX - r.left) / Math.max(1, r.width);
          void openInlineSlideHf('header', rel > 0.66 ? 'right' : rel > 0.33 ? 'center' : 'left');
        }}
      >
        {#if !resolvedHf.suppressed}
          <span class="shf-z left">{resolvedHf.zones.header_left}</span>
          <span class="shf-z center">{resolvedHf.zones.header_center}</span>
          <span class="shf-z right">{resolvedHf.zones.header_right}</span>
        {:else if masterMode}
          <span class="shf-z left">Header (hidden on Title Slide)</span>
        {/if}
      </div>
    {/if}

    <!-- Bottom Footer Double-Click Margin Zone -->
    {#if hfInlineBand === 'footer'}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="slide-hf-inline-editor is-footer"
        style="top: {resolvedMaster.footer_y_pct}%; font-family: {hfFontCss}; color: {hfColor}; font-size: {Math.max(9, Math.round(effectiveHf.font_size * scaleFactor))}px;"
        onpointerdown={(e) => e.stopPropagation()}
      >
        <input
          type="text"
          class="shf-in-inp left"
          data-shf="footer_left"
          placeholder="Footer Left ({'{date}'})"
          value={effectiveHf.footer_left}
          oninput={(e) => onUpdateHeaderFooterZone?.('footer_left', (e.currentTarget as HTMLInputElement).value)}
          onkeydown={(e) => {
            if (e.key === 'Escape' || e.key === 'Enter') {
              e.preventDefault();
              hfInlineBand = null;
            }
          }}
        />
        <input
          type="text"
          class="shf-in-inp center"
          data-shf="footer_center"
          placeholder="Footer Center"
          value={effectiveHf.footer_center}
          oninput={(e) => onUpdateHeaderFooterZone?.('footer_center', (e.currentTarget as HTMLInputElement).value)}
          onkeydown={(e) => {
            if (e.key === 'Escape' || e.key === 'Enter') {
              e.preventDefault();
              hfInlineBand = null;
            }
          }}
        />
        <input
          type="text"
          class="shf-in-inp right"
          data-shf="footer_right"
          placeholder="Footer Right ({'{slide}'})"
          value={effectiveHf.footer_right}
          oninput={(e) => onUpdateHeaderFooterZone?.('footer_right', (e.currentTarget as HTMLInputElement).value)}
          onkeydown={(e) => {
            if (e.key === 'Escape' || e.key === 'Enter') {
              e.preventDefault();
              hfInlineBand = null;
            }
          }}
        />
        <button
          type="button"
          class="shf-in-btn"
          title="Header & Footer Options"
          onclick={() => {
            hfInlineBand = null;
            onOpenHeaderFooterModal?.();
          }}
        >⚙</button>
        <button type="button" class="shf-in-btn done" title="Done (Esc)" onclick={() => (hfInlineBand = null)}>✓</button>
      </div>
    {:else}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="slide-hf-band is-footer is-editable"
        class:has-divider={effectiveHf.footer_divider && !resolvedHf.suppressed}
        class:is-master-guide={masterMode}
        style="top: {resolvedMaster.footer_y_pct}%; color: {hfColor}; opacity: {resolvedHf.suppressed ? 0.35 : effectiveHf.opacity}; font-family: {hfFontCss}; font-size: {Math.max(6, Math.round(effectiveHf.font_size * scaleFactor))}px;"
        title="Double-click to edit slide footer"
        ondblclick={(e) => {
          e.stopPropagation();
          const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
          const rel = (e.clientX - r.left) / Math.max(1, r.width);
          void openInlineSlideHf('footer', rel > 0.66 ? 'right' : rel > 0.33 ? 'center' : 'left');
        }}
      >
        {#if !resolvedHf.suppressed}
          <span class="shf-z left">{resolvedHf.zones.footer_left}</span>
          <span class="shf-z center">{resolvedHf.zones.footer_center}</span>
          <span class="shf-z right">{resolvedHf.zones.footer_right}</span>
        {:else if masterMode}
          <span class="shf-z left">Footer (hidden on Title Slide)</span>
        {/if}
      </div>
    {/if}
  {:else if !resolvedHf.suppressed}
    <!-- Present Mode / Thumbnail / Print Static Dynamic Header & Footer -->
    {#if resolvedHf.zones.header_left || resolvedHf.zones.header_center || resolvedHf.zones.header_right}
      <div
        class="slide-hf-band is-header"
        class:has-divider={effectiveHf.header_divider}
        style="top: {resolvedMaster.header_y_pct}%; color: {hfColor}; opacity: {effectiveHf.opacity}; font-family: {hfFontCss}; font-size: {Math.max(4, Math.round(effectiveHf.font_size * scaleFactor))}px;"
      >
        <span class="shf-z left">{resolvedHf.zones.header_left}</span>
        <span class="shf-z center">{resolvedHf.zones.header_center}</span>
        <span class="shf-z right">{resolvedHf.zones.header_right}</span>
      </div>
    {/if}
    {#if resolvedHf.zones.footer_left || resolvedHf.zones.footer_center || resolvedHf.zones.footer_right}
      <div
        class="slide-hf-band is-footer"
        class:has-divider={effectiveHf.footer_divider}
        style="top: {resolvedMaster.footer_y_pct}%; color: {hfColor}; opacity: {effectiveHf.opacity}; font-family: {hfFontCss}; font-size: {Math.max(4, Math.round(effectiveHf.font_size * scaleFactor))}px;"
      >
        <span class="shf-z left">{resolvedHf.zones.footer_left}</span>
        <span class="shf-z center">{resolvedHf.zones.footer_center}</span>
        <span class="shf-z right">{resolvedHf.zones.footer_right}</span>
      </div>
    {/if}
  {/if}
</div>

<style>
  .slide-stage {
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 9;
    overflow: hidden;
    user-select: none;
    border-radius: 12px;
    box-shadow: 0 18px 46px rgba(0, 0, 0, 0.36);
  }
  /* Off-slide pasteboard in Editor mode so Morph objects can be staged freely outside slide edges */
  .slide-stage:not(.is-mini):not(.is-readonly) {
    overflow: visible;
    outline: 1px solid rgba(var(--accent-rgb, 148, 163, 184), 0.38);
    box-shadow: 0 22px 54px rgba(0, 0, 0, 0.42), 0 0 0 1px rgba(255, 255, 255, 0.08);
  }
  .slide-stage.is-mini {
    border-radius: 6px;
    box-shadow: none;
    pointer-events: none;
  }
  .snap-guide-v {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 1px;
    background: #38bdf8;
    box-shadow: 0 0 6px #38bdf8;
    z-index: 999;
    pointer-events: none;
  }
  .snap-guide-h {
    position: absolute;
    left: 0;
    right: 0;
    height: 1px;
    background: #38bdf8;
    box-shadow: 0 0 6px #38bdf8;
    z-index: 999;
    pointer-events: none;
  }
  .space-guide-h {
    position: absolute;
    height: 0;
    border-top: 1.5px dashed #f97316;
    z-index: 998;
    pointer-events: none;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .space-guide-h::before,
  .space-guide-h::after {
    content: '';
    position: absolute;
    top: -4px;
    width: 1.5px;
    height: 8px;
    background: #f97316;
  }
  .space-guide-h::before { left: 0; }
  .space-guide-h::after { right: 0; }
  .space-guide-v {
    position: absolute;
    width: 0;
    border-left: 1.5px dashed #f97316;
    z-index: 998;
    pointer-events: none;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .space-guide-v::before,
  .space-guide-v::after {
    content: '';
    position: absolute;
    left: -4px;
    width: 8px;
    height: 1.5px;
    background: #f97316;
  }
  .space-guide-v::before { top: 0; }
  .space-guide-v::after { bottom: 0; }
  .sg-pill {
    position: absolute;
    background: #f97316;
    color: #ffffff;
    font-size: 9px;
    font-weight: 700;
    padding: 0 4px;
    border-radius: 999px;
    line-height: 1.4;
    white-space: nowrap;
  }
  .marquee-box {
    position: absolute;
    z-index: 995;
    pointer-events: none;
    border: 1.5px solid #38bdf8;
    background: rgba(56, 189, 248, 0.14);
    border-radius: 3px;
  }
  .slide-el {
    position: absolute;
    box-sizing: border-box;
    cursor: grab;
  }
  .slide-stage.is-readonly .slide-el {
    cursor: default;
  }
  .slide-el:active {
    cursor: grabbing;
  }
  .slide-el.locked {
    cursor: not-allowed;
  }
  .slide-el.selected {
    outline: 2px solid #38bdf8;
    outline-offset: 2px;
  }
  .slide-el.has-shadow {
    filter: drop-shadow(0 10px 18px rgba(0, 0, 0, 0.36));
  }
  .slide-el.build-hidden {
    pointer-events: none;
  }
  .slide-el.anim-fade_in {
    animation: elFadeIn 0.38s ease-out both;
  }
  .slide-el.anim-fly_up {
    animation: elFlyUp 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .slide-el.anim-zoom_in {
    animation: elZoomIn 0.36s cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  @keyframes elFadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes elFlyUp {
    from { opacity: 0; translate: 0 24px; }
    to { opacity: 1; translate: 0 0; }
  }
  @keyframes elZoomIn {
    from { opacity: 0; scale: 0.86; }
    to { opacity: 1; scale: 1; }
  }
  .anim-badge {
    position: absolute;
    top: -8px;
    left: -8px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: var(--brand, #0b72a8);
    color: var(--brand-ink, #fff);
    font-size: 10px;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 25;
    pointer-events: none;
  }
  /* Dock floating quick-action bar 12px below selection (flipping above clear of rotate stem near bottom edge) */
  .el-mini-tb {
    position: absolute;
    top: calc(100% + 12px);
    left: 50%;
    transform: translateX(-50%);
    z-index: 45;
    background: var(--panel, #0f2342);
    color: var(--ink, #f8fafc);
    border: 1px solid rgba(var(--accent-rgb, 185, 211, 238), 0.34);
    border-radius: 999px;
    padding: 2px 6px;
    display: flex;
    align-items: center;
    gap: 2px;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.44);
    white-space: nowrap;
  }
  .el-mini-tb.flip-top {
    top: auto;
    bottom: calc(100% + 44px);
  }
  .mtb-btn {
    font-size: 11px;
    padding: 2px 6px;
    border-radius: 999px;
    color: var(--ink, #f8fafc);
    cursor: pointer;
  }
  .mtb-btn:hover {
    background: rgba(var(--accent-rgb, 185, 211, 238), 0.18);
  }
  .mtb-btn.del {
    color: var(--danger-soft);
  }
  .slide-master-footer {
    position: absolute;
    left: 4%;
    right: 4%;
    bottom: 2.5%;
    display: flex;
    justify-content: space-between;
    pointer-events: none;
    opacity: 0.72;
    z-index: 5;
  }
  .el-text-view,
  .el-textarea {
    width: 100%;
    height: 100%;
    padding: 4px 6px;
    box-sizing: border-box;
    line-height: 1.28;
    white-space: pre-wrap;
    word-break: break-word;
    overflow: hidden;
    border-radius: 4px;
  }
  .el-textarea {
    border: none;
    outline: none;
    resize: none;
    cursor: text;
    user-select: text;
  }
  .el-text-line {
    min-height: 1em;
  }
  .slide-gram-hit {
    text-decoration: underline wavy 2px;
    background: rgba(59, 130, 246, 0.16);
    border-radius: 2px;
    cursor: pointer;
  }
  .el-img {
    width: 100%;
    height: 100%;
    display: block;
  }
  .el-img-empty {
    width: 100%;
    height: 100%;
    border: 1.5px dashed rgba(148, 163, 184, 0.5);
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
  }
  .el-shape-wrap {
    position: relative;
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .el-shape-svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .shape-label,
  .shape-label-input {
    position: relative;
    z-index: 2;
    text-align: center;
    padding: 4px 10px;
    font-weight: 600;
    width: 90%;
    background: transparent;
    border: none;
    outline: none;
  }
  .el-table-wrap {
    width: 100%;
    height: 100%;
    overflow: hidden;
    border-radius: 6px;
  }
  .el-table {
    width: 100%;
    height: 100%;
    border-collapse: collapse;
    table-layout: fixed;
  }
  .el-table th,
  .el-table td {
    border: 1px solid rgba(148, 163, 184, 0.35);
    padding: 4px 6px;
    text-align: left;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .tbl-cell-input {
    width: 100%;
    background: transparent;
    border: none;
    outline: none;
    font: inherit;
    color: inherit;
    padding: 0;
  }
  .tbl-cell-input.is-head {
    color: inherit;
    font-weight: 700;
  }
  .el-chart-wrap {
    width: 100%;
    height: 100%;
    border-radius: 10px;
    padding: 8px;
    display: flex;
    flex-direction: column;
    border: 1px solid rgba(148, 163, 184, 0.25);
  }
  .chart-title {
    font-weight: 700;
    text-align: center;
    margin-bottom: 4px;
    flex-shrink: 0;
  }
  .chart-svg {
    flex: 1;
    width: 100%;
    min-height: 0;
  }

  /* Selection Resize & Rotate Handles */
  .rz-handle {
    position: absolute;
    width: 9px;
    height: 9px;
    background: #ffffff;
    border: 2px solid #0284c7;
    border-radius: 2px;
    z-index: 20;
  }
  .rz-handle.nw { left: -5px; top: -5px; cursor: nwse-resize; }
  .rz-handle.n  { left: calc(50% - 4.5px); top: -5px; cursor: ns-resize; }
  .rz-handle.ne { right: -5px; top: -5px; cursor: nesw-resize; }
  .rz-handle.e  { right: -5px; top: calc(50% - 4.5px); cursor: ew-resize; }
  .rz-handle.se { right: -5px; bottom: -5px; cursor: nwse-resize; }
  .rz-handle.s  { left: calc(50% - 4.5px); bottom: -5px; cursor: ns-resize; }
  .rz-handle.sw { left: -5px; bottom: -5px; cursor: nesw-resize; }
  .rz-handle.w  { left: -5px; top: calc(50% - 4.5px); cursor: ew-resize; }

  .rot-handle {
    position: absolute;
    top: -22px;
    left: calc(50% - 6px);
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: #f97316;
    border: 2px solid #ffffff;
    cursor: grab;
    z-index: 20;
  }
  .el-text-view.is-code-block {
    border-radius: 10px;
    padding: 10px 14px;
    border: 1px solid rgba(148, 163, 184, 0.35);
    white-space: pre-wrap;
    font-variant-ligatures: none;
  }
  .el-shape-svg.is-icon-svg {
    padding: 8%;
    box-sizing: border-box;
  }

  /* Live Slide Master Layer */
  .master-accent-bar {
    position: absolute;
    z-index: 0;
    pointer-events: none;
  }
  .master-accent-bar.pos-top {
    top: 0;
    left: 0;
    right: 0;
  }
  .master-accent-bar.pos-bottom {
    bottom: 0;
    left: 0;
    right: 0;
  }
  .master-accent-bar.pos-left {
    top: 0;
    bottom: 0;
    left: 0;
  }
  .master-corner-logo {
    position: absolute;
    z-index: 1;
    width: auto;
    max-width: 18%;
    object-fit: contain;
    pointer-events: none;
    user-select: none;
  }
  .master-corner-logo.pos-top_left {
    top: 3%;
    left: 3.2%;
  }
  .master-corner-logo.pos-top_right {
    top: 3%;
    right: 3.2%;
  }
  .master-corner-logo.pos-bottom_left {
    bottom: 3%;
    left: 3.2%;
  }
  .master-corner-logo.pos-bottom_right {
    bottom: 3%;
    right: 3.2%;
  }
  .master-mode-badge {
    position: absolute;
    top: 8px;
    right: 10px;
    z-index: 80;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 9.5px;
    font-weight: 800;
    letter-spacing: 0.08em;
    background: rgba(124, 58, 237, 0.88);
    color: #ffffff;
    pointer-events: none;
  }

  /* PowerPoint-Grade Dynamic 3-Zone Header & Footer */
  .slide-hf-band {
    position: absolute;
    left: 4%;
    right: 4%;
    min-height: 4.8%;
    z-index: 40;
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    align-items: center;
    gap: 8px;
    pointer-events: none;
    line-height: 1.2;
  }
  .slide-hf-band.is-editable {
    pointer-events: auto;
    cursor: text;
    border-radius: 4px;
    border: 1px dashed transparent;
    transition: border-color 0.14s ease, background 0.14s ease;
  }
  .slide-hf-band.is-editable:hover,
  .slide-hf-band.is-master-guide {
    border-color: rgba(56, 189, 248, 0.55);
    background: rgba(56, 189, 248, 0.08);
  }
  .slide-hf-band.is-header.has-divider {
    border-bottom: 1px solid currentColor;
    padding-bottom: 2px;
  }
  .slide-hf-band.is-footer.has-divider {
    border-top: 1px solid currentColor;
    padding-top: 2px;
  }
  .shf-z {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .shf-z.left {
    text-align: left;
  }
  .shf-z.center {
    text-align: center;
  }
  .shf-z.right {
    text-align: right;
  }
  .slide-hf-inline-editor {
    position: absolute;
    left: 4%;
    right: 4%;
    z-index: 95;
    display: grid;
    grid-template-columns: 1fr 1fr 1fr auto auto;
    align-items: center;
    gap: 5px;
    padding: 3px 6px;
    border-radius: 6px;
    background: rgba(15, 23, 42, 0.86);
    border: 1.5px dashed #38bdf8;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    backdrop-filter: blur(8px);
  }
  .shf-in-inp {
    width: 100%;
    min-width: 0;
    background: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(148, 163, 184, 0.35);
    border-radius: 4px;
    padding: 2px 6px;
    color: #f8fafc;
    font: inherit;
    outline: none;
  }
  .shf-in-inp:focus {
    border-color: #38bdf8;
  }
  .shf-in-inp.center {
    text-align: center;
  }
  .shf-in-inp.right {
    text-align: right;
  }
  .shf-in-btn {
    padding: 2px 6px;
    border-radius: 5px;
    font-size: 11px;
    color: #e2e8f0;
    background: rgba(255, 255, 255, 0.14);
    border: none;
    cursor: pointer;
  }
  .shf-in-btn.done {
    background: #0284c7;
    color: #ffffff;
    font-weight: 700;
  }
  .connectors-svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    overflow: visible;
    pointer-events: none;
    z-index: 42;
  }
  .conn-group {
    pointer-events: auto;
    cursor: pointer;
  }
  .conn-hit {
    pointer-events: stroke;
  }
  .conn-port {
    position: absolute;
    width: 11px;
    height: 11px;
    border-radius: 50%;
    background: #38bdf8;
    border: 2px solid #ffffff;
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.35);
    padding: 0;
    cursor: crosshair;
    z-index: 65;
    transform: translate(-50%, -50%);
    transition: transform 0.1s ease, background 0.1s ease;
  }
  .conn-port:hover,
  .conn-port.snapped {
    transform: translate(-50%, -50%) scale(1.35);
    background: #f97316;
  }
  .conn-port.port-top {
    left: 50%;
    top: 0%;
  }
  .conn-port.port-right {
    left: 100%;
    top: 50%;
  }
  .conn-port.port-bottom {
    left: 50%;
    top: 100%;
  }
  .conn-port.port-left {
    left: 0%;
    top: 50%;
  }
  .conn-end-handle {
    position: absolute;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: #f97316;
    border: 2px solid #ffffff;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.45);
    transform: translate(-50%, -50%);
    cursor: grab;
    z-index: 70;
    padding: 0;
  }
  .conn-end-handle.attached {
    background: #10b981;
  }
</style>

<script module lang="ts">
  export type StoryboardNodeType = 'scene' | 'character' | 'note' | 'plot_beat';

  export const NODE_TYPE_META: Record<StoryboardNodeType, { label: string; color: string }> = {
    scene: { label: 'Scene', color: '#2E75B6' },
    character: { label: 'Character', color: '#10B981' },
    note: { label: 'Note', color: '#F59E0B' },
    plot_beat: { label: 'Plot Beat', color: '#EC4899' }
  };

  export interface StoryboardNode {
    id: string;
    title: string;
    summary: string;
    section_anchor: string;
    anticipation: number;
    beat_done: boolean;
    foreshadowing: string;
    payoff_done: boolean;
    word_target: number;
    x: number;
    y: number;
    color: string;
    node_type: StoryboardNodeType;
    image_filename: string;
    image_src_kind: '' | 'media' | 'gallery';
    image_fit: 'cover' | 'contain';
  }

  export interface StoryboardEdge {
    id: string;
    source_id: string;
    target_id: string;
    label: string;
    color: string;
  }

  export interface StoryboardViewport {
    x: number;
    y: number;
    zoom: number;
  }

  export interface StoryboardGraph {
    scenes: StoryboardNode[];
    edges: StoryboardEdge[];
    viewport: StoryboardViewport;
  }

  export interface StoryboardHeadingOption {
    id: string;
    level: number;
    text: string;
  }

  export function normalizeStoryboardGraph(raw: unknown): StoryboardGraph {
    const obj = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>;
    const rawScenes = Array.isArray(obj.scenes)
      ? obj.scenes
      : Array.isArray(obj.nodes)
        ? obj.nodes
        : [];
    const scenes: StoryboardNode[] = [];
    const idSet = new Set<string>();

    rawScenes.forEach((item, idx) => {
      if (!item || typeof item !== 'object') return;
      const rec = item as Record<string, unknown>;
      const id = String(rec.id || `sc_${idx + 1}_${Math.random().toString(36).slice(2, 6)}`);
      if (idSet.has(id)) return;
      idSet.add(id);

      const defaultX = 80 + (idx % 4) * 330;
      const defaultY = 70 + Math.floor(idx / 4) * 330;
      const x = typeof rec.x === 'number' && Number.isFinite(rec.x) ? rec.x : defaultX;
      const y = typeof rec.y === 'number' && Number.isFinite(rec.y) ? rec.y : defaultY;
      const color = typeof rec.color === 'string' && /^#[0-9a-fA-F]{6}$/.test(rec.color) ? rec.color : '';
      const imgFile = typeof rec.image_filename === 'string' ? rec.image_filename.trim() : '';
      const rawKind = typeof rec.image_src_kind === 'string' ? rec.image_src_kind.toLowerCase() : '';
      const imgKind: '' | 'media' | 'gallery' = !imgFile
        ? ''
        : rawKind === 'gallery'
          ? 'gallery'
          : 'media';
      const imgFit: 'cover' | 'contain' = rec.image_fit === 'contain' ? 'contain' : 'cover';
      const rawType = typeof rec.node_type === 'string' ? rec.node_type.toLowerCase() : 'scene';
      const nodeType: StoryboardNodeType =
        rawType === 'character' || rawType === 'note' || rawType === 'plot_beat' ? rawType : 'scene';

      scenes.push({
        id,
        title: String(rec.title || `Beat ${idx + 1}`),
        summary: String(rec.summary || ''),
        section_anchor: String(rec.section_anchor || ''),
        anticipation: typeof rec.anticipation === 'number' ? Math.max(1, Math.min(10, Math.round(rec.anticipation))) : 5,
        beat_done: Boolean(rec.beat_done),
        foreshadowing: String(rec.foreshadowing || ''),
        payoff_done: Boolean(rec.payoff_done),
        word_target: typeof rec.word_target === 'number' ? Math.max(0, Math.round(rec.word_target)) : 0,
        x,
        y,
        color,
        node_type: nodeType,
        image_filename: imgFile,
        image_src_kind: imgKind,
        image_fit: imgFit
      });
    });

    const rawEdges = Array.isArray(obj.edges) ? obj.edges : [];
    const edges: StoryboardEdge[] = [];
    const seenPairs = new Set<string>();
    rawEdges.forEach((e, idx) => {
      if (!e || typeof e !== 'object') return;
      const rec = e as Record<string, unknown>;
      const source_id = String(rec.source_id || '').trim();
      const target_id = String(rec.target_id || '').trim();
      if (!source_id || !target_id || source_id === target_id) return;
      if (!idSet.has(source_id) || !idSet.has(target_id)) return;
      const pairKey = `${source_id}->${target_id}`;
      if (seenPairs.has(pairKey)) return;
      seenPairs.add(pairKey);
      const color = typeof rec.color === 'string' && /^#[0-9a-fA-F]{6}$/.test(rec.color) ? rec.color : '';
      edges.push({
        id: String(rec.id || `edge_${idx + 1}_${Math.random().toString(36).slice(2, 6)}`),
        source_id,
        target_id,
        label: String(rec.label || ''),
        color
      });
    });

    const rawVp = (obj.viewport && typeof obj.viewport === 'object' ? obj.viewport : {}) as Record<string, unknown>;
    const vpX = typeof rawVp.x === 'number' && Number.isFinite(rawVp.x) ? rawVp.x : 0;
    const vpY = typeof rawVp.y === 'number' && Number.isFinite(rawVp.y) ? rawVp.y : 0;
    const vpZoom = typeof rawVp.zoom === 'number' && Number.isFinite(rawVp.zoom) ? Math.max(0.3, Math.min(1.8, rawVp.zoom)) : 1;

    return {
      scenes,
      edges,
      viewport: { x: vpX, y: vpY, zoom: vpZoom }
    };
  }
</script>

<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import ColorPalettePicker from './shared/ColorPalettePicker.svelte';
  import GalleryImagePickerModal from './shared/GalleryImagePickerModal.svelte';
  import { getGallery, uploadDocumentMedia, type GalleryItem } from '../lib/bridge';

  interface Props {
    graph: StoryboardGraph;
    headingOptions: StoryboardHeadingOption[];
    onChange: (next: StoryboardGraph) => void;
    onJumpAnchor: (anchorText: string) => void;
    onSendToComment: (node: StoryboardNode) => void;
    onNotify: (msg: string) => void;
    onClose: () => void;
  }

  let { graph, headingOptions, onChange, onJumpAnchor, onSendToComment, onNotify, onClose }: Props = $props();

  const NODE_W = 286;
  const PORT_Y_OFFSET = 54;
  const EST_NODE_H = 310;
  const MIN_ZOOM = 0.3;
  const MAX_ZOOM = 1.8;

  let canvasEl = $state<HTMLDivElement | null>(null);
  let fileInputEl = $state<HTMLInputElement | null>(null);
  let uploadTargetNodeId = $state<string | null>(null);

  // Local viewport mirrors graph.viewport for 60fps smooth pan/zoom without flooding DB saves on every mousemove
  let vp = $state<StoryboardViewport>({ x: 0, y: 0, zoom: 1 });
  let lastGraphVpKey = '';
  let wheelSaveTimer: ReturnType<typeof setTimeout> | null = null;

  $effect(() => {
    const gvp = graph.viewport || { x: 0, y: 0, zoom: 1 };
    const key = `${gvp.x},${gvp.y},${gvp.zoom}`;
    if (key !== lastGraphVpKey) {
      lastGraphVpKey = key;
      vp = { ...gvp };
    }
  });

  // Interaction states
  let spacePressed = $state(false);
  let panning = $state<{ startClientX: number; startClientY: number; origX: number; origY: number } | null>(null);
  let draggingNode = $state<{
    nodeId: string;
    startClientX: number;
    startClientY: number;
    origX: number;
    origY: number;
    liveX: number;
    liveY: number;
  } | null>(null);
  let connecting = $state<{
    sourceId: string;
    startX: number;
    startY: number;
    curX: number;
    curY: number;
    hoverTargetId: string | null;
  } | null>(null);
  let dragOverImageNodeId = $state<string | null>(null);
  let uploadingNodeId = $state<string | null>(null);

  // Selected edge popover
  let selectedEdgeId = $state<string | null>(null);
  let edgePopoverPos = $state<{ x: number; y: number } | null>(null);

  // Gallery modal state
  let showGalleryModal = $state(false);
  let galleryTargetNodeId = $state<string | null>(null);
  let galleryItems = $state<GalleryItem[]>([]);

  const selectedEdge = $derived.by(() => graph.edges.find((e) => e.id === selectedEdgeId) || null);
  const linkedCount = $derived.by(() => graph.scenes.filter((s) => s.section_anchor.trim().length > 0).length);

  // Helper: live node position (reflects in-flight drag immediately)
  function getNodePos(node: StoryboardNode): { x: number; y: number } {
    if (draggingNode && draggingNode.nodeId === node.id) {
      return { x: draggingNode.liveX, y: draggingNode.liveY };
    }
    return { x: node.x, y: node.y };
  }

  function screenToWorld(clientX: number, clientY: number): { x: number; y: number } {
    const rect = canvasEl?.getBoundingClientRect();
    if (!rect) return { x: clientX, y: clientY };
    return {
      x: (clientX - rect.left - vp.x) / vp.zoom,
      y: (clientY - rect.top - vp.y) / vp.zoom
    };
  }

  function bezierPath(x1: number, y1: number, x2: number, y2: number): string {
    const dx = Math.max(72, Math.abs(x2 - x1) * 0.48);
    const c1x = x1 + dx;
    const c2x = x2 - dx;
    return `M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${c1x.toFixed(1)} ${y1.toFixed(1)}, ${c2x.toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`;
  }

  function edgeGeometry(edge: StoryboardEdge) {
    const src = graph.scenes.find((n) => n.id === edge.source_id);
    const dst = graph.scenes.find((n) => n.id === edge.target_id);
    if (!src || !dst) return null;
    const p1 = getNodePos(src);
    const p2 = getNodePos(dst);
    const x1 = p1.x + NODE_W;
    const y1 = p1.y + PORT_Y_OFFSET;
    const x2 = p2.x;
    const y2 = p2.y + PORT_Y_OFFSET;
    const mx = (x1 + x2) / 2;
    const my = (y1 + y2) / 2;
    return {
      path: bezierPath(x1, y1, x2, y2),
      x1,
      y1,
      x2,
      y2,
      mx,
      my
    };
  }

  function imageUrlForNode(node: StoryboardNode): string {
    if (!node.image_filename) return '';
    const enc = encodeURIComponent(node.image_filename);
    return node.image_src_kind === 'gallery' ? `/gallery/${enc}` : `/media/${enc}`;
  }

  function commitGraph(next: Partial<StoryboardGraph>) {
    const mergedVp = next.viewport ?? vp;
    lastGraphVpKey = `${mergedVp.x},${mergedVp.y},${mergedVp.zoom}`;
    onChange({
      scenes: next.scenes ?? graph.scenes,
      edges: next.edges ?? graph.edges,
      viewport: { ...mergedVp }
    });
  }

  // Node CRUD
  function addNode(nodeType: StoryboardNodeType = 'scene') {
    const rect = canvasEl?.getBoundingClientRect();
    let x = 80;
    let y = 80;
    if (rect) {
      const center = screenToWorld(rect.left + rect.width * 0.5, rect.top + rect.height * 0.45);
      const jitter = (graph.scenes.length % 5) * 26;
      x = Math.round(center.x - NODE_W / 2 + jitter);
      y = Math.round(center.y - 120 + jitter);
    } else {
      x = 80 + (graph.scenes.length % 4) * 330;
      y = 70 + Math.floor(graph.scenes.length / 4) * 330;
    }

    const idx = graph.scenes.length + 1;
    const typeLabel = NODE_TYPE_META[nodeType].label;
    const nextNode: StoryboardNode = {
      id: `sc_${Date.now().toString(36)}_${idx}`,
      title: `${typeLabel} ${idx}`,
      summary: '',
      section_anchor: '',
      anticipation: 5,
      beat_done: false,
      foreshadowing: '',
      payoff_done: false,
      word_target: 0,
      x,
      y,
      color: '',
      node_type: nodeType,
      image_filename: '',
      image_src_kind: '',
      image_fit: 'cover'
    };
    commitGraph({ scenes: [...graph.scenes, nextNode] });
  }

  // Auto-create missing Scene nodes from the active Word document's H1 / H2 headings (preserves existing nodes & positions)
  function syncFromOutline() {
    const outlineTargets = headingOptions.filter((h) => h.level === 1 || h.level === 2);
    if (outlineTargets.length === 0) {
      onNotify('Add Heading 1 or Heading 2 sections in your Word document first to sync.');
      return;
    }
    const existingAnchors = new Set(
      graph.scenes.map((s) => s.section_anchor.trim().toLowerCase()).filter(Boolean)
    );
    const missing = outlineTargets.filter(
      (h) => !existingAnchors.has(h.id.toLowerCase()) && !existingAnchors.has(h.text.trim().toLowerCase())
    );
    if (missing.length === 0) {
      onNotify('Storyboard is already synced with all H1/H2 headings.');
      return;
    }

    // Place newly created outline nodes neatly below or to the right of existing nodes without touching existing (x, y)
    const maxY = graph.scenes.reduce((acc, n) => Math.max(acc, n.y), -260);
    const baseY = graph.scenes.length === 0 ? 70 : Math.round(maxY + 360);
    const baseX = 80;
    const stamp = Date.now().toString(36);

    const created: StoryboardNode[] = missing.map((h, i) => ({
      id: `sc_out_${stamp}_${i + 1}`,
      title: h.text.slice(0, 140),
      summary: '',
      section_anchor: h.id,
      anticipation: 5,
      beat_done: false,
      foreshadowing: '',
      payoff_done: false,
      word_target: 0,
      x: baseX + (i % 4) * 340,
      y: baseY + Math.floor(i / 4) * 350,
      color: '',
      node_type: 'scene',
      image_filename: '',
      image_src_kind: '',
      image_fit: 'cover'
    }));

    // Connect sequential newly synced scenes lightly when creating multiple outline scenes
    const newEdges: StoryboardEdge[] = [];
    for (let i = 0; i < created.length - 1; i += 1) {
      newEdges.push({
        id: `edge_out_${stamp}_${i + 1}`,
        source_id: created[i].id,
        target_id: created[i + 1].id,
        label: '',
        color: ''
      });
    }

    const nextScenes = [...graph.scenes, ...created];
    const nextEdges = [...graph.edges, ...newEdges];
    commitGraph({ scenes: nextScenes, edges: nextEdges });
    requestAnimationFrame(() => fitToView(nextScenes));
    onNotify(`Synced ${created.length} ${created.length === 1 ? 'scene' : 'scenes'} from Word H1/H2 outline.`);
  }

  function updateNode(id: string, patch: Partial<StoryboardNode>) {
    commitGraph({
      scenes: graph.scenes.map((n) => (n.id === id ? { ...n, ...patch } : n))
    });
  }

  function deleteNode(id: string) {
    if (selectedEdgeId) {
      const edge = graph.edges.find((e) => e.id === selectedEdgeId);
      if (edge && (edge.source_id === id || edge.target_id === id)) {
        selectedEdgeId = null;
        edgePopoverPos = null;
      }
    }
    commitGraph({
      scenes: graph.scenes.filter((n) => n.id !== id),
      edges: graph.edges.filter((e) => e.source_id !== id && e.target_id !== id)
    });
  }

  function createEdge(sourceId: string, targetId: string) {
    if (!sourceId || !targetId || sourceId === targetId) return;
    if (graph.edges.some((e) => e.source_id === sourceId && e.target_id === targetId)) {
      onNotify('Those two nodes are already connected.');
      return;
    }
    const edge: StoryboardEdge = {
      id: `edge_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 5)}`,
      source_id: sourceId,
      target_id: targetId,
      label: '',
      color: ''
    };
    commitGraph({ edges: [...graph.edges, edge] });
  }

  function updateEdge(edgeId: string, patch: Partial<StoryboardEdge>) {
    commitGraph({
      edges: graph.edges.map((e) => (e.id === edgeId ? { ...e, ...patch } : e))
    });
  }

  function deleteEdge(edgeId: string) {
    selectedEdgeId = null;
    edgePopoverPos = null;
    commitGraph({
      edges: graph.edges.filter((e) => e.id !== edgeId)
    });
  }

  // Auto-Layout & Fit-to-View
  function autoLayoutNodes() {
    if (graph.scenes.length === 0) return;
    // Simple topological depth assignment so connected workflows flow left -> right
    const inDeg = new Map<string, number>();
    const adj = new Map<string, string[]>();
    for (const n of graph.scenes) {
      inDeg.set(n.id, 0);
      adj.set(n.id, []);
    }
    for (const e of graph.edges) {
      adj.get(e.source_id)?.push(e.target_id);
      inDeg.set(e.target_id, (inDeg.get(e.target_id) || 0) + 1);
    }

    const colOf = new Map<string, number>();
    const queue: string[] = [];
    for (const n of graph.scenes) {
      if ((inDeg.get(n.id) || 0) === 0) {
        colOf.set(n.id, 0);
        queue.push(n.id);
      }
    }
    while (queue.length > 0) {
      const cur = queue.shift()!;
      const curCol = colOf.get(cur) || 0;
      for (const nxt of adj.get(cur) || []) {
        const nextCol = Math.max(colOf.get(nxt) ?? 0, curCol + 1);
        colOf.set(nxt, Math.min(nextCol, 12));
        const rem = (inDeg.get(nxt) || 1) - 1;
        inDeg.set(nxt, rem);
        if (rem === 0) queue.push(nxt);
      }
    }
    // Fallback for cycles or disconnected nodes
    const colBuckets = new Map<number, StoryboardNode[]>();
    graph.scenes.forEach((n, idx) => {
      const col = colOf.has(n.id) ? colOf.get(n.id)! : idx % 4;
      const arr = colBuckets.get(col) || [];
      arr.push(n);
      colBuckets.set(col, arr);
    });

    const positioned = new Map<string, { x: number; y: number }>();
    const sortedCols = Array.from(colBuckets.keys()).sort((a, b) => a - b);
    sortedCols.forEach((col, cIdx) => {
      const nodesInCol = colBuckets.get(col) || [];
      nodesInCol.forEach((n, rIdx) => {
        positioned.set(n.id, {
          x: 70 + cIdx * 360,
          y: 70 + rIdx * 355
        });
      });
    });

    const nextScenes = graph.scenes.map((n) => {
      const pos = positioned.get(n.id);
      return pos ? { ...n, x: pos.x, y: pos.y } : n;
    });
    commitGraph({ scenes: nextScenes });
    requestAnimationFrame(() => fitToView(nextScenes));
  }

  function fitToView(customNodes?: StoryboardNode[]) {
    const nodes = customNodes ?? graph.scenes;
    const rect = canvasEl?.getBoundingClientRect();
    if (!rect || nodes.length === 0) {
      vp = { x: 0, y: 0, zoom: 1 };
      commitGraph({ viewport: vp });
      return;
    }

    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const n of nodes) {
      minX = Math.min(minX, n.x);
      minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + NODE_W);
      maxY = Math.max(maxY, n.y + EST_NODE_H);
    }

    const pad = 64;
    const spanW = Math.max(NODE_W, maxX - minX);
    const spanH = Math.max(EST_NODE_H, maxY - minY);
    const scaleX = (rect.width - pad * 2) / spanW;
    const scaleY = (rect.height - pad * 2) / spanH;
    const nextZoom = Number(Math.max(MIN_ZOOM, Math.min(1.15, Math.min(scaleX, scaleY))).toFixed(2));
    const nextX = Math.round((rect.width - spanW * nextZoom) / 2 - minX * nextZoom);
    const nextY = Math.round((rect.height - spanH * nextZoom) / 2 - minY * nextZoom);

    vp = { x: nextX, y: nextY, zoom: nextZoom };
    commitGraph({ viewport: vp });
  }

  function setZoomAtCenter(nextZoomRaw: number) {
    const nextZoom = Number(Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, nextZoomRaw)).toFixed(2));
    const rect = canvasEl?.getBoundingClientRect();
    if (!rect) {
      vp = { ...vp, zoom: nextZoom };
      commitGraph({ viewport: vp });
      return;
    }
    const cx = rect.width / 2;
    const cy = rect.height / 2;
    const wx = (cx - vp.x) / vp.zoom;
    const wy = (cy - vp.y) / vp.zoom;
    vp = {
      x: Math.round(cx - wx * nextZoom),
      y: Math.round(cy - wy * nextZoom),
      zoom: nextZoom
    };
    commitGraph({ viewport: vp });
  }

  // Canvas pointer & wheel events
  function handleCanvasPointerDown(e: PointerEvent) {
    // Middle click, Space+click, or left-click directly on empty canvas surface starts pan
    const target = e.target as HTMLElement | null;
    const clickedOnCard = Boolean(target?.closest('.sb-node-card') || target?.closest('.edge-popover'));
    const shouldPan = e.button === 1 || (spacePressed && e.button === 0) || (!clickedOnCard && e.button === 0);

    if (!shouldPan) return;
    if (e.button === 1) e.preventDefault();
    if (!target?.closest('.edge-popover')) {
      selectedEdgeId = null;
      edgePopoverPos = null;
    }

    panning = {
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: vp.x,
      origY: vp.y
    };
    canvasEl?.setPointerCapture?.(e.pointerId);
  }

  function handleCanvasWheel(e: WheelEvent) {
    e.preventDefault();
    const rect = canvasEl?.getBoundingClientRect();
    if (!rect) return;
    const factor = e.deltaY < 0 ? 1.09 : 0.92;
    const nextZoom = Number(Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, vp.zoom * factor)).toFixed(3));
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const wx = (mx - vp.x) / vp.zoom;
    const wy = (my - vp.y) / vp.zoom;
    vp = {
      x: Math.round(mx - wx * nextZoom),
      y: Math.round(my - wy * nextZoom),
      zoom: Number(nextZoom.toFixed(2))
    };
    if (wheelSaveTimer) clearTimeout(wheelSaveTimer);
    wheelSaveTimer = setTimeout(() => {
      commitGraph({ viewport: vp });
      wheelSaveTimer = null;
    }, 450);
  }

  function startNodeDrag(e: PointerEvent, node: StoryboardNode) {
    if (e.button !== 0 || spacePressed) return;
    const target = e.target as HTMLElement | null;
    if (target?.closest('input, textarea, select, button, .cp-wrap')) return;
    e.stopPropagation();
    selectedEdgeId = null;
    edgePopoverPos = null;
    draggingNode = {
      nodeId: node.id,
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: node.x,
      origY: node.y,
      liveX: node.x,
      liveY: node.y
    };
  }

  function startConnecting(e: PointerEvent, node: StoryboardNode) {
    if (e.button !== 0) return;
    e.stopPropagation();
    e.preventDefault();
    selectedEdgeId = null;
    edgePopoverPos = null;
    const pos = getNodePos(node);
    const sx = pos.x + NODE_W;
    const sy = pos.y + PORT_Y_OFFSET;
    const cur = screenToWorld(e.clientX, e.clientY);
    connecting = {
      sourceId: node.id,
      startX: sx,
      startY: sy,
      curX: cur.x,
      curY: cur.y,
      hoverTargetId: null
    };
  }

  function handleWindowPointerMove(e: PointerEvent) {
    if (panning) {
      vp = {
        ...vp,
        x: Math.round(panning.origX + (e.clientX - panning.startClientX)),
        y: Math.round(panning.origY + (e.clientY - panning.startClientY))
      };
      return;
    }

    if (draggingNode) {
      const dx = (e.clientX - draggingNode.startClientX) / vp.zoom;
      const dy = (e.clientY - draggingNode.startClientY) / vp.zoom;
      draggingNode = {
        ...draggingNode,
        liveX: Math.round(draggingNode.origX + dx),
        liveY: Math.round(draggingNode.origY + dy)
      };
      return;
    }

    if (connecting) {
      const pt = screenToWorld(e.clientX, e.clientY);
      // Detect hover over any target node card or input port
      const elAtPt = document.elementFromPoint(e.clientX, e.clientY) as HTMLElement | null;
      const cardEl = elAtPt?.closest('[data-sb-node-id]') as HTMLElement | null;
      const candId = cardEl?.getAttribute('data-sb-node-id') || null;
      const validHover = candId && candId !== connecting.sourceId ? candId : null;
      connecting = {
        ...connecting,
        curX: pt.x,
        curY: pt.y,
        hoverTargetId: validHover
      };
    }
  }

  function handleWindowPointerUp(e: PointerEvent) {
    if (panning) {
      panning = null;
      commitGraph({ viewport: vp });
    }
    if (draggingNode) {
      const finished = draggingNode;
      draggingNode = null;
      if (finished.liveX !== finished.origX || finished.liveY !== finished.origY) {
        updateNode(finished.nodeId, { x: finished.liveX, y: finished.liveY });
      }
    }
    if (connecting) {
      const conn = connecting;
      connecting = null;
      const elAtPt = document.elementFromPoint(e.clientX, e.clientY) as HTMLElement | null;
      const cardEl = elAtPt?.closest('[data-sb-node-id]') as HTMLElement | null;
      const targetId = cardEl?.getAttribute('data-sb-node-id') || conn.hoverTargetId;
      if (targetId && targetId !== conn.sourceId) {
        createEdge(conn.sourceId, targetId);
      }
    }
  }

  function handleKeyDown(e: KeyboardEvent) {
    const tag = (e.target as HTMLElement | null)?.tagName;
    const isEditing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (e.target as HTMLElement | null)?.isContentEditable;
    if (e.code === 'Space' && !isEditing) {
      spacePressed = true;
    } else if (e.key === 'Escape') {
      selectedEdgeId = null;
      edgePopoverPos = null;
      connecting = null;
    } else if ((e.key === 'Delete' || e.key === 'Backspace') && selectedEdgeId && !isEditing) {
      deleteEdge(selectedEdgeId);
    }
  }

  function handleKeyUp(e: KeyboardEvent) {
    if (e.code === 'Space') {
      spacePressed = false;
    }
  }

  function handleEdgeClick(e: MouseEvent, edge: StoryboardEdge) {
    e.stopPropagation();
    const rect = canvasEl?.getBoundingClientRect();
    selectedEdgeId = edge.id;
    if (rect) {
      const px = Math.max(16, Math.min(rect.width - 250, e.clientX - rect.left - 110));
      const py = Math.max(16, Math.min(rect.height - 140, e.clientY - rect.top + 12));
      edgePopoverPos = { x: px, y: py };
    }
  }

  // Image Upload (disk drag-and-drop or file picker) & 3D Gallery picker
  async function uploadImageForNode(nodeId: string, file: File) {
    if (!file.type.startsWith('image/')) {
      onNotify('Please drop or pick a PNG, JPG, WebP, or GIF image.');
      return;
    }
    uploadingNodeId = nodeId;
    try {
      const res = await uploadDocumentMedia(file);
      updateNode(nodeId, {
        image_filename: res.media.filename,
        image_src_kind: 'media'
      });
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Image upload failed.');
    } finally {
      uploadingNodeId = null;
    }
  }

  function triggerDiskImagePicker(nodeId: string) {
    uploadTargetNodeId = nodeId;
    if (fileInputEl) {
      fileInputEl.value = '';
      fileInputEl.click();
    }
  }

  async function handleDiskFileSelected(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    const targetId = uploadTargetNodeId;
    input.value = '';
    if (!file || !targetId) return;
    await uploadImageForNode(targetId, file);
  }

  async function handleImageDrop(e: DragEvent, nodeId: string) {
    e.preventDefault();
    e.stopPropagation();
    dragOverImageNodeId = null;
    const file = e.dataTransfer?.files?.[0];
    if (file) {
      await uploadImageForNode(nodeId, file);
    }
  }

  async function openGalleryForNode(nodeId: string) {
    galleryTargetNodeId = nodeId;
    showGalleryModal = true;
    try {
      const res = await getGallery();
      galleryItems = res.items;
    } catch {
      galleryItems = [];
    }
  }

  function handleSelectGalleryItem(item: GalleryItem) {
    if (galleryTargetNodeId) {
      updateNode(galleryTargetNodeId, {
        image_filename: item.filename,
        image_src_kind: 'gallery'
      });
    }
    showGalleryModal = false;
    galleryTargetNodeId = null;
  }

  onMount(() => {
    window.addEventListener('pointermove', handleWindowPointerMove);
    window.addEventListener('pointerup', handleWindowPointerUp);
    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
  });

  onDestroy(() => {
    if (wheelSaveTimer) clearTimeout(wheelSaveTimer);
    window.removeEventListener('pointermove', handleWindowPointerMove);
    window.removeEventListener('pointerup', handleWindowPointerUp);
    window.removeEventListener('keydown', handleKeyDown);
    window.removeEventListener('keyup', handleKeyUp);
  });
</script>

<section class="sb-workspace no-print" aria-label="Storyboard Workflow Node Canvas">
  <!-- Compact Theme-Reflective Toolbar -->
  <header class="sb-toolbar hairline-b">
    <div class="sb-tb-left">
      <button type="button" class="orange-pop-cta sb-primary-btn" onclick={() => addNode('scene')} title="Add a new Storyboard Scene node">
        + Add Node
      </button>
      <button
        type="button"
        class="sb-tb-btn inner-fill"
        onclick={syncFromOutline}
        title="Auto-create missing Scene nodes from Word H1/H2 headings (preserves existing nodes and positions)"
      >
        Sync from Outline
      </button>
      <button type="button" class="sb-tb-btn inner-fill" onclick={autoLayoutNodes} title="Arrange connected nodes neatly left-to-right">
        Auto-Layout
      </button>
      <button type="button" class="sb-tb-btn inner-fill" onclick={() => fitToView()} title="Fit all nodes into view">
        Fit View
      </button>
      <span class="sb-stats" title="Nodes, Bezier connections, and linked Word sections">
        {graph.scenes.length} nodes · {graph.edges.length} links · {linkedCount} linked
      </span>
    </div>

    <div class="sb-tb-center">
      <span class="sb-hint">Middle-drag or Space+drag to pan · Drag ports to connect</span>
    </div>

    <div class="sb-tb-right">
      <div class="sb-zoom-box inner-fill" title="Canvas zoom">
        <button type="button" class="sb-z-btn" onclick={() => setZoomAtCenter(vp.zoom - 0.1)} aria-label="Zoom out">−</button>
        <input
          type="range"
          min="30"
          max="180"
          step="5"
          value={Math.round(vp.zoom * 100)}
          class="sb-z-slider"
          aria-label="Zoom slider"
          oninput={(e) => setZoomAtCenter(Number((e.currentTarget as HTMLInputElement).value) / 100)}
        />
        <button type="button" class="sb-z-btn" onclick={() => setZoomAtCenter(vp.zoom + 0.1)} aria-label="Zoom in">+</button>
        <span class="sb-z-pct">{Math.round(vp.zoom * 100)}%</span>
      </div>

      <button type="button" class="sb-tb-btn inner-fill" onclick={onClose} title="Return to Word Document">
        Document →
      </button>
    </div>
  </header>

  <input
    bind:this={fileInputEl}
    type="file"
    accept="image/png,image/jpeg,image/webp,image/gif"
    class="hidden-inp"
    onchange={handleDiskFileSelected}
  />

  <!-- Infinite Dot-Grid Pan/Zoom Canvas -->
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <div
    bind:this={canvasEl}
    class="sb-canvas"
    class:is-panning={Boolean(panning)}
    class:space-pan={spacePressed && !panning}
    role="application"
    aria-label="Infinite Storyboard Workflow Node Canvas"
    style="background-size: {Math.max(10, 24 * vp.zoom)}px {Math.max(10, 24 * vp.zoom)}px; background-position: {vp.x}px {vp.y}px;"
    onpointerdown={handleCanvasPointerDown}
    onwheel={handleCanvasWheel}
  >
    {#if graph.scenes.length === 0}
      <div class="sb-empty-card inner-fill">
        <strong class="sb-empty-title font-juno-serif">Visual Storyboard Canvas</strong>
        <p class="sb-empty-desc">
          Map plot beats, research flows, or document sections with visual cards, centered reference images, and curved connectors linked straight to your Word headings.
        </p>
        <button type="button" class="orange-pop-cta sb-primary-btn" onclick={() => addNode('scene')}>+ Create First Node</button>
      </div>
    {/if}

    <!-- World Coordinate Stage -->
    <div
      class="sb-world"
      style="transform: translate({vp.x}px, {vp.y}px) scale({vp.zoom}); transform-origin: 0 0;"
    >
      <!-- SVG Curved Bezier Connectors Layer -->
      <svg class="sb-edges-svg" aria-label="Storyboard connections">
        <defs>
          <marker id="sb-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="currentColor" />
          </marker>
        </defs>

        {#each graph.edges as edge (edge.id)}
          {@const geom = edgeGeometry(edge)}
          {#if geom}
            {@const isSel = selectedEdgeId === edge.id}
            {@const strokeCol = edge.color || (isSel ? 'var(--brand)' : 'var(--accent)')}
            <g class="sb-edge-group" style="color: {strokeCol};">
              <!-- Wide transparent click target -->
              <!-- svelte-ignore a11y_click_events_have_key_events -->
              <!-- svelte-ignore a11y_no_static_element_interactions -->
              <path
                d={geom.path}
                fill="none"
                stroke="transparent"
                stroke-width="18"
                class="sb-edge-hit"
                onclick={(e) => handleEdgeClick(e, edge)}
              />
              <!-- Visible Bezier curve -->
              <path
                d={geom.path}
                fill="none"
                stroke={strokeCol}
                stroke-width={isSel ? 3.2 : 2.2}
                stroke-linecap="round"
                marker-end="url(#sb-arrow)"
                class="sb-edge-stroke"
              />
              {#if edge.label.trim()}
                <!-- svelte-ignore a11y_click_events_have_key_events -->
                <!-- svelte-ignore a11y_no_static_element_interactions -->
                <g transform="translate({geom.mx}, {geom.my})" class="sb-edge-pill-g" onclick={(e) => handleEdgeClick(e, edge)}>
                  <rect
                    x={-(Math.max(44, edge.label.length * 6.8 + 18) / 2)}
                    y="-12"
                    width={Math.max(44, edge.label.length * 6.8 + 18)}
                    height="24"
                    rx="12"
                    class="sb-edge-label-bg"
                    stroke={strokeCol}
                  />
                  <text text-anchor="middle" dominant-baseline="central" class="sb-edge-label-txt">
                    {edge.label.slice(0, 28)}
                  </text>
                </g>
              {/if}
            </g>
          {/if}
        {/each}

        <!-- Active Live Connection Draft Wire -->
        {#if connecting}
          <path
            d={bezierPath(connecting.startX, connecting.startY, connecting.curX, connecting.curY)}
            fill="none"
            stroke="var(--brand)"
            stroke-width="2.4"
            stroke-dasharray="6 5"
            stroke-linecap="round"
          />
          <circle cx={connecting.curX} cy={connecting.curY} r="4.5" fill="var(--brand)" />
        {/if}
      </svg>

      <!-- Storyboard Node Cards -->
      {#each graph.scenes as node (node.id)}
        {@const pos = getNodePos(node)}
        {@const typeMeta = NODE_TYPE_META[node.node_type] ?? NODE_TYPE_META.scene}
        {@const accent = node.color || typeMeta.color}
        {@const imgUrl = imageUrlForNode(node)}
        {@const isLinked = node.section_anchor.trim().length > 0}
        {@const matchedHeading = isLinked
          ? (headingOptions.find((h) => h.id === node.section_anchor) || headingOptions.find((h) => h.text.trim().toLowerCase() === node.section_anchor.trim().toLowerCase()))
          : undefined}
        {@const linkedLabel = matchedHeading?.text || node.section_anchor}
        {@const resolvedSelectVal = matchedHeading ? matchedHeading.id : node.section_anchor}
        {@const isDropTarget = connecting?.hoverTargetId === node.id}

        <article
          class="sb-node-card"
          class:is-dragging={draggingNode?.nodeId === node.id}
          class:is-connect-target={isDropTarget}
          data-sb-node-id={node.id}
          style="left: {pos.x}px; top: {pos.y}px; width: {NODE_W}px; --node-accent: {accent};"
          ondragover={(e) => {
            e.preventDefault();
            dragOverImageNodeId = node.id;
          }}
          ondragleave={() => {
            if (dragOverImageNodeId === node.id) dragOverImageNodeId = null;
          }}
          ondrop={(e) => handleImageDrop(e, node.id)}
        >
          <!-- Top Accent Bar + Compact Type Strip -->
          <div class="node-accent-bar" style="background: {accent};"></div>
          <div class="node-type-strip">
            <select
              class="node-type-sel"
              value={node.node_type}
              aria-label="Node type"
              title="Node type (Scene, Character, Note, Plot Beat)"
              style="color: {accent};"
              onchange={(e) =>
                updateNode(node.id, {
                  node_type: (e.currentTarget as HTMLSelectElement).value as StoryboardNodeType
                })}
            >
              <option value="scene">Scene</option>
              <option value="character">Character</option>
              <option value="note">Note</option>
              <option value="plot_beat">Plot Beat</option>
            </select>
            <button
              type="button"
              class="node-cmt-btn"
              title={isLinked
                ? `Send to Word Comment linked to "${linkedLabel}"`
                : 'Send this node as a margin comment in Juno Word'}
              onclick={() => onSendToComment(node)}
            >
              💬 Comment
            </button>
          </div>

          <!-- Input Port (Left) -->
          <button
            type="button"
            class="node-port port-in"
            class:port-hot={isDropTarget}
            title="Drop connector here to link into this node"
            aria-label="Input connection port"
            onpointerdown={(e) => e.stopPropagation()}
          ></button>

          <!-- Output Port (Right) -->
          <button
            type="button"
            class="node-port port-out"
            title="Drag from here to connect to another node"
            aria-label="Output connection port"
            onpointerdown={(e) => startConnecting(e, node)}
          ></button>

          <!-- Draggable Node Header -->
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div class="node-header" onpointerdown={(e) => startNodeDrag(e, node)}>
            <span class="drag-grip" title="Drag card">⋮⋮</span>
            {#if isLinked}
              <span class="linked-badge" title="Linked to Word heading: {linkedLabel}" aria-label="Linked to Word section">
                <svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.7">
                  <path d="M6.8 9.2a3 3 0 0 0 4.2 0l1.8-1.8a3 3 0 0 0-4.2-4.2L7.5 4.3" stroke-linecap="round" />
                  <path d="M9.2 6.8a3 3 0 0 0-4.2 0L3.2 8.6a3 3 0 1 0 4.2 4.2l1.1-1.1" stroke-linecap="round" />
                </svg>
              </span>
            {/if}
            <input
              type="text"
              class="node-title-inp"
              value={node.title}
              placeholder="Node title…"
              aria-label="Node title"
              onpointerdown={(e) => e.stopPropagation()}
              oninput={(e) => updateNode(node.id, { title: (e.currentTarget as HTMLInputElement).value })}
            />
            <div class="node-head-tools" onpointerdown={(e) => e.stopPropagation()}>
              <ColorPalettePicker
                value={node.color || '#4F46E5'}
                variant="swatch"
                title="Node accent color"
                allowClear={true}
                onChange={(hex) => updateNode(node.id, { color: hex })}
                onClear={() => updateNode(node.id, { color: '' })}
              />
              <button
                type="button"
                class="node-del-btn"
                title="Delete node"
                aria-label="Delete node"
                onclick={() => deleteNode(node.id)}
              >×</button>
            </div>
          </div>

          <!-- Encapsulated Auto-Centered Drag-and-Drop Image Frame -->
          <div
            class="node-img-frame"
            class:has-img={Boolean(imgUrl)}
            class:drag-over={dragOverImageNodeId === node.id}
          >
            {#if uploadingNodeId === node.id}
              <div class="img-uploading">Uploading image…</div>
            {:else if imgUrl}
              <img
                src={imgUrl}
                alt={node.title || 'Storyboard reference'}
                class="node-img"
                style="object-fit: {node.image_fit}; object-position: center;"
                draggable="false"
              />
              <div class="img-overlay-tools">
                <button
                  type="button"
                  class="img-pill"
                  title={node.image_fit === 'cover' ? 'Switch to Contain (show full image)' : 'Switch to Cover (fill frame cleanly)'}
                  onclick={() => updateNode(node.id, { image_fit: node.image_fit === 'cover' ? 'contain' : 'cover' })}
                >
                  {node.image_fit === 'cover' ? 'Contain' : 'Cover'}
                </button>
                <button
                  type="button"
                  class="img-pill"
                  title="Upload replacement from disk"
                  onclick={() => triggerDiskImagePicker(node.id)}
                >Disk</button>
                <button
                  type="button"
                  class="img-pill"
                  title="Pick from 3D Gallery"
                  onclick={() => openGalleryForNode(node.id)}
                >Gallery</button>
                <button
                  type="button"
                  class="img-pill img-rm"
                  title="Remove image"
                  aria-label="Remove image"
                  onclick={() => updateNode(node.id, { image_filename: '', image_src_kind: '' })}
                >×</button>
              </div>
            {:else}
              <div class="img-empty">
                <button
                  type="button"
                  class="img-pick-main"
                  onclick={() => triggerDiskImagePicker(node.id)}
                  title="Drop an image here or click to pick from disk"
                >
                  <span class="img-drop-ic">🖼</span>
                  <span>Drop image or click Disk</span>
                </button>
                <button
                  type="button"
                  class="img-gal-btn"
                  onclick={() => openGalleryForNode(node.id)}
                  title="Pick from local 3D Gallery"
                >
                  3D Gallery
                </button>
              </div>
            {/if}
          </div>

          <!-- Editable Description -->
          <div class="node-body">
            <textarea
              class="node-desc"
              rows="3"
              placeholder="Write scene notes, beat details, or cause & effect…"
              aria-label="Node description"
              value={node.summary}
              oninput={(e) => updateNode(node.id, { summary: (e.currentTarget as HTMLTextAreaElement).value })}
            ></textarea>
          </div>

          <!-- Live Two-Way Link to Word Document Section (stable heading IDs + legacy text fallback) -->
          <div class="node-footer hairline-t">
            <select
              class="node-anchor-sel"
              value={resolvedSelectVal}
              aria-label="Link to Word document heading"
              title={headingOptions.length === 0 ? 'Add H1/H2/H3 headings in your Word document to link sections' : 'Link this node to a Word section heading'}
              onchange={(e) => updateNode(node.id, { section_anchor: (e.currentTarget as HTMLSelectElement).value })}
            >
              <option value="">— Link Word section —</option>
              {#if !matchedHeading && isLinked}
                <option value={node.section_anchor}>Saved · {node.section_anchor}</option>
              {/if}
              {#each headingOptions as h, hIdx (h.id)}
                <option value={h.id}>{'  '.repeat(Math.max(0, h.level - 1))}H{h.level} #{hIdx + 1} · {h.text}</option>
              {/each}
            </select>

            <button
              type="button"
              class="node-goto-btn"
              disabled={!isLinked}
              title={isLinked ? `Jump to "${matchedHeading?.text || node.section_anchor}" in Word` : 'Select a Word heading first'}
              onclick={() => {
                if (isLinked) onJumpAnchor(matchedHeading?.id || node.section_anchor);
              }}
            >
              Go to section →
            </button>
          </div>
        </article>
      {/each}
    </div>

    <!-- Selected Edge Label / Color / Delete Popover -->
    {#if selectedEdge && edgePopoverPos}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="edge-popover aerogel-rain"
        style="left: {edgePopoverPos.x}px; top: {edgePopoverPos.y}px;"
        onpointerdown={(e) => e.stopPropagation()}
      >
        <div class="ep-head">
          <span class="ep-title">Connector</span>
          <button
            type="button"
            class="ep-x"
            aria-label="Close connector popover"
            onclick={() => {
              selectedEdgeId = null;
              edgePopoverPos = null;
            }}
          >×</button>
        </div>
        <input
          type="text"
          class="ep-inp inner-fill"
          placeholder="Connector label (e.g. leads to, flashback)…"
          value={selectedEdge.label}
          oninput={(e) => updateEdge(selectedEdge.id, { label: (e.currentTarget as HTMLInputElement).value })}
        />
        <div class="ep-foot">
          <ColorPalettePicker
            value={selectedEdge.color || '#0EA5E9'}
            variant="swatch"
            title="Connector color"
            allowClear={true}
            onChange={(hex) => updateEdge(selectedEdge.id, { color: hex })}
            onClear={() => updateEdge(selectedEdge.id, { color: '' })}
          />
          <button type="button" class="ep-del" onclick={() => deleteEdge(selectedEdge.id)}>Delete Link</button>
        </div>
      </div>
    {/if}
  </div>
</section>

<GalleryImagePickerModal
  open={showGalleryModal}
  items={galleryItems}
  subtitle="Pick any local artwork from gallery/ for this Storyboard node"
  onSelect={handleSelectGalleryItem}
  onClose={() => {
    showGalleryModal = false;
    galleryTargetNodeId = null;
  }}
/>

<style>
  .sb-workspace {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    background: rgba(var(--bg-rgb), 0.32);
  }

  .sb-toolbar {
    padding: 7px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    background: rgba(var(--panel-rgb), 0.88);
    flex-shrink: 0;
  }

  .sb-tb-left,
  .sb-tb-center,
  .sb-tb-right {
    display: flex;
    align-items: center;
    gap: 7px;
  }

  .sb-primary-btn {
    padding: 5px 12px;
    font-size: 11.5px;
    border-radius: 9px;
  }

  .sb-tb-btn {
    padding: 5px 10px;
    font-size: 11.5px;
    border-radius: 9px;
    color: var(--ink);
  }

  .sb-tb-btn:hover {
    border-color: var(--accent);
  }

  .sb-stats {
    font-size: 11px;
    color: var(--muted);
    padding-left: 4px;
    white-space: nowrap;
  }

  .sb-hint {
    font-size: 11px;
    color: var(--muted);
    opacity: 0.85;
  }

  .sb-zoom-box {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 8px;
    border-radius: 9px;
  }

  .sb-z-btn {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    color: var(--ink);
    font-size: 13px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .sb-z-btn:hover {
    background: rgba(var(--accent-rgb), 0.16);
  }

  .sb-z-slider {
    width: 76px;
    accent-color: var(--brand);
    cursor: pointer;
  }

  .sb-z-pct {
    font-size: 10.5px;
    color: var(--ink);
    min-width: 34px;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }

  .hidden-inp {
    display: none;
  }

  /* Infinite Dot-Grid Canvas */
  .sb-canvas {
    position: relative;
    flex: 1;
    min-height: 0;
    overflow: hidden;
    user-select: none;
    cursor: grab;
    background-color: rgba(var(--bg-rgb), 0.55);
    background-image: radial-gradient(circle, rgba(var(--accent-rgb), 0.28) 1.25px, transparent 1.25px);
  }

  .sb-canvas.space-pan {
    cursor: grab;
  }

  .sb-canvas.is-panning {
    cursor: grabbing;
  }

  .sb-empty-card {
    position: absolute;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    z-index: 6;
    max-width: 400px;
    padding: 22px 24px;
    border-radius: 18px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    background: rgba(var(--panel-rgb), 0.92);
    border: 1px solid rgba(var(--accent-rgb), 0.25);
    box-shadow: 0 18px 40px rgba(0, 0, 0, 0.2);
  }

  .sb-empty-title {
    font-size: 17px;
    color: var(--ink);
  }

  .sb-empty-desc {
    margin: 0;
    font-size: 12px;
    line-height: 1.5;
    color: var(--muted);
  }

  .sb-world {
    position: absolute;
    left: 0;
    top: 0;
    width: 1px;
    height: 1px;
    will-change: transform;
  }

  /* SVG Connector Layer */
  .sb-edges-svg {
    position: absolute;
    left: 0;
    top: 0;
    width: 1px;
    height: 1px;
    overflow: visible;
    pointer-events: none;
    z-index: 2;
  }

  .sb-edge-hit {
    pointer-events: stroke;
    cursor: pointer;
  }

  .sb-edge-stroke {
    pointer-events: none;
    transition: stroke-width 0.12s ease;
  }

  .sb-edge-pill-g {
    pointer-events: all;
    cursor: pointer;
  }

  .sb-edge-label-bg {
    fill: rgba(var(--panel-rgb), 0.96);
    stroke-width: 1.4;
  }

  .sb-edge-label-txt {
    fill: var(--ink);
    font-size: 11px;
    font-weight: 600;
  }

  /* Rich Storyboard Node Card */
  .sb-node-card {
    position: absolute;
    z-index: 4;
    border-radius: 14px;
    background: rgba(var(--panel-rgb), 0.96);
    border: 1px solid rgba(var(--accent-rgb), 0.26);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.2);
    display: flex;
    flex-direction: column;
    overflow: visible;
    user-select: text;
    transition: box-shadow 0.14s ease, border-color 0.14s ease;
  }

  .sb-node-card.is-dragging {
    z-index: 20;
    box-shadow: 0 20px 44px rgba(0, 0, 0, 0.32);
    border-color: var(--node-accent, var(--brand));
  }

  .sb-node-card.is-connect-target {
    border-color: var(--brand);
    box-shadow: 0 0 0 3px rgba(var(--accent-rgb), 0.35), 0 12px 30px rgba(0, 0, 0, 0.24);
  }

  .node-accent-bar {
    height: 5px;
    width: 100%;
    border-radius: 13px 13px 0 0;
  }

  .node-type-strip {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 4px 10px 0;
  }

  .node-type-sel {
    background: transparent;
    border: none;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    padding: 1px 2px;
    cursor: pointer;
    outline: none;
  }

  .node-type-sel option {
    background: rgba(var(--panel-rgb), 0.98);
    color: var(--ink);
  }

  .node-cmt-btn {
    font-size: 10px;
    padding: 2px 7px;
    border-radius: 6px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.35);
    border: 1px solid rgba(var(--accent-rgb), 0.18);
    white-space: nowrap;
  }

  .node-cmt-btn:hover {
    color: var(--ink);
    border-color: var(--accent);
  }

  /* Connection Ports */
  .node-port {
    position: absolute;
    top: 54px;
    transform: translateY(-50%);
    width: 14px;
    height: 14px;
    border-radius: 999px;
    background: rgba(var(--panel-rgb), 0.98);
    border: 2.5px solid var(--node-accent, var(--accent));
    z-index: 12;
    cursor: crosshair;
    padding: 0;
    transition: transform 0.12s ease, background 0.12s ease;
  }

  .port-in {
    left: -8px;
  }

  .port-out {
    right: -8px;
  }

  .node-port:hover,
  .node-port.port-hot {
    transform: translateY(-50%) scale(1.28);
    background: var(--node-accent, var(--brand));
  }

  /* Header */
  .node-header {
    display: flex;
    align-items: center;
    gap: 5px;
    padding: 8px 10px 6px;
    cursor: grab;
  }

  .node-header:active {
    cursor: grabbing;
  }

  .drag-grip {
    font-size: 11px;
    color: var(--muted);
    letter-spacing: -1px;
    user-select: none;
    flex-shrink: 0;
  }

  .linked-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 20px;
    height: 20px;
    border-radius: 6px;
    background: rgba(var(--accent-rgb), 0.16);
    color: var(--accent);
    flex-shrink: 0;
  }

  .node-title-inp {
    flex: 1;
    min-width: 0;
    background: transparent;
    border: none;
    border-bottom: 1px solid transparent;
    color: var(--ink);
    font-size: 13px;
    font-weight: 700;
    padding: 2px 3px;
    outline: none;
  }

  .node-title-inp:focus {
    border-bottom-color: var(--node-accent, var(--accent));
  }

  .node-head-tools {
    display: flex;
    align-items: center;
    gap: 3px;
    flex-shrink: 0;
  }

  .node-del-btn {
    width: 22px;
    height: 22px;
    border-radius: 6px;
    color: var(--muted);
    font-size: 15px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .node-del-btn:hover {
    color: #ef4444;
    background: rgba(239, 68, 68, 0.12);
  }

  /* Encapsulated Auto-Centered Image Frame */
  .node-img-frame {
    position: relative;
    margin: 2px 10px 6px;
    height: 136px;
    border-radius: 10px;
    overflow: hidden;
    background: rgba(var(--bg-rgb), 0.45);
    border: 1px dashed rgba(var(--accent-rgb), 0.28);
    display: flex;
    align-items: center;
    justify-content: center;
    transition: border-color 0.14s ease, background 0.14s ease;
  }

  .node-img-frame.has-img {
    border-style: solid;
    border-color: rgba(var(--accent-rgb), 0.22);
    background: rgba(var(--bg-rgb), 0.72);
  }

  .node-img-frame.drag-over {
    border-style: solid;
    border-color: var(--brand);
    background: rgba(var(--accent-rgb), 0.14);
  }

  .node-img {
    width: 100%;
    height: 100%;
    display: block;
    object-fit: cover;
    object-position: center;
  }

  .img-overlay-tools {
    position: absolute;
    inset: auto 6px 6px 6px;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 4px;
    opacity: 0;
    transition: opacity 0.14s ease;
  }

  .node-img-frame:hover .img-overlay-tools,
  .node-img-frame:focus-within .img-overlay-tools {
    opacity: 1;
  }

  .img-pill {
    padding: 3px 7px;
    border-radius: 6px;
    font-size: 10px;
    font-weight: 600;
    background: rgba(15, 23, 42, 0.84);
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.18);
    backdrop-filter: blur(4px);
  }

  .img-pill:hover {
    background: var(--brand);
    color: var(--brand-ink);
  }

  .img-pill.img-rm:hover {
    background: #ef4444;
    color: #fff;
  }

  .img-empty {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 8px;
  }

  .img-pick-main {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    font-size: 11px;
    color: var(--muted);
    padding: 4px 8px;
    border-radius: 8px;
  }

  .img-pick-main:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.1);
  }

  .img-drop-ic {
    font-size: 17px;
    line-height: 1;
  }

  .img-gal-btn {
    padding: 3px 9px;
    border-radius: 7px;
    font-size: 10.5px;
    color: var(--accent);
    background: rgba(var(--accent-rgb), 0.12);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
  }

  .img-gal-btn:hover {
    background: rgba(var(--accent-rgb), 0.22);
  }

  .img-uploading {
    font-size: 11.5px;
    color: var(--accent);
    font-weight: 600;
  }

  /* Description Body */
  .node-body {
    padding: 2px 10px 8px;
  }

  .node-desc {
    width: 100%;
    resize: vertical;
    min-height: 58px;
    max-height: 180px;
    background: rgba(var(--bg-rgb), 0.32);
    border: 1px solid rgba(var(--accent-rgb), 0.16);
    border-radius: 8px;
    padding: 6px 8px;
    color: var(--ink);
    font-size: 11.5px;
    line-height: 1.42;
    outline: none;
    font-family: inherit;
  }

  .node-desc:focus {
    border-color: var(--node-accent, var(--accent));
  }

  /* Two-Way Word Section Link Footer */
  .node-footer {
    padding: 7px 10px 9px;
    display: flex;
    align-items: center;
    gap: 6px;
    background: rgba(var(--bg-rgb), 0.22);
    border-radius: 0 0 13px 13px;
  }

  .node-anchor-sel {
    flex: 1;
    min-width: 0;
    background: rgba(var(--panel-rgb), 0.9);
    border: 1px solid rgba(var(--accent-rgb), 0.22);
    border-radius: 7px;
    color: var(--ink);
    font-size: 11px;
    padding: 4px 6px;
    outline: none;
  }

  .node-goto-btn {
    padding: 4px 8px;
    border-radius: 7px;
    font-size: 10.5px;
    font-weight: 600;
    white-space: nowrap;
    background: var(--brand);
    color: var(--brand-ink);
    transition: opacity 0.12s ease;
  }

  .node-goto-btn:disabled {
    opacity: 0.35;
    cursor: not-allowed;
    background: rgba(var(--bg-rgb), 0.45);
    color: var(--muted);
  }

  /* Edge Editor Popover */
  .edge-popover {
    position: absolute;
    z-index: 40;
    width: 236px;
    padding: 10px 11px;
    border-radius: 12px;
    background: rgba(var(--panel-rgb), 0.97);
    border: 1px solid rgba(var(--accent-rgb), 0.32);
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.3);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .ep-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .ep-title {
    font-size: 11px;
    font-weight: 700;
    color: var(--muted);
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }

  .ep-x {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    color: var(--muted);
    font-size: 14px;
  }

  .ep-inp {
    width: 100%;
    padding: 5px 8px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
    outline: none;
  }

  .ep-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .ep-del {
    padding: 4px 9px;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 600;
    color: #ef4444;
    background: rgba(239, 68, 68, 0.12);
    border: 1px solid rgba(239, 68, 68, 0.25);
  }

  .ep-del:hover {
    background: #ef4444;
    color: #fff;
  }

  @media (max-width: 960px) {
    .sb-tb-center {
      display: none;
    }
  }
</style>

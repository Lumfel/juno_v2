<script module lang="ts">
  export type StoryboardNodeType = 'scene' | 'character' | 'image' | 'note';

  export const NODE_TYPE_META: Record<StoryboardNodeType, { label: string; color: string }> = {
    scene: { label: 'Scene', color: '#2E75B6' },
    character: { label: 'Character', color: '#10B981' },
    image: { label: 'Image', color: '#EC4899' },
    note: { label: 'Note', color: '#F59E0B' }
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
    char_role: string;
    char_arc: string;
    char_traits: string;
    traits: string[];
    text_blocks: string[];
  }

  export interface StoryboardGroup {
    id: string;
    title: string;
    x: number;
    y: number;
    w: number;
    h: number;
    color: string;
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
    groups: StoryboardGroup[];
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
        rawType === 'character' || rawType === 'image' || rawType === 'note' ? rawType : 'scene';

      const rawTraits = Array.isArray(rec.traits)
        ? rec.traits.map((t) => String(t || '').trim()).filter(Boolean).slice(0, 40)
        : String(rec.char_traits || '')
            .split(',')
            .map((t) => t.trim())
            .filter(Boolean)
            .slice(0, 40);
      const rawTextBlocks = Array.isArray(rec.text_blocks)
        ? rec.text_blocks.map((b) => String(b ?? '')).slice(0, 20)
        : [];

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
        image_fit: imgFit,
        char_role: String(rec.char_role || ''),
        char_arc: String(rec.char_arc || ''),
        char_traits: rawTraits.join(', '),
        traits: rawTraits,
        text_blocks: rawTextBlocks
      });
    });

    const rawGroups = Array.isArray(obj.groups) ? obj.groups : [];
    const groups: StoryboardGroup[] = [];
    const groupIds = new Set<string>();
    rawGroups.forEach((g, idx) => {
      if (!g || typeof g !== 'object') return;
      const rec = g as Record<string, unknown>;
      const id = String(rec.id || `grp_${idx + 1}_${Math.random().toString(36).slice(2, 6)}`);
      if (groupIds.has(id)) return;
      groupIds.add(id);
      const x = typeof rec.x === 'number' && Number.isFinite(rec.x) ? rec.x : 40 + idx * 420;
      const y = typeof rec.y === 'number' && Number.isFinite(rec.y) ? rec.y : 30;
      const w = typeof rec.w === 'number' && Number.isFinite(rec.w) ? Math.max(280, Math.min(3200, rec.w)) : 680;
      const h = typeof rec.h === 'number' && Number.isFinite(rec.h) ? Math.max(240, Math.min(2400, rec.h)) : 460;
      const color = typeof rec.color === 'string' && /^#[0-9a-fA-F]{6}$/.test(rec.color) ? rec.color : '#6366F1';
      groups.push({
        id,
        title: String(rec.title || `Act ${idx + 1}`),
        x,
        y,
        w,
        h,
        color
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
      groups,
      viewport: { x: vpX, y: vpY, zoom: vpZoom }
    };
  }
</script>

<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import ColorPalettePicker from './shared/ColorPalettePicker.svelte';
  import ContextMenu, { type ContextMenuItem } from './shared/ContextMenu.svelte';
  import GalleryImagePickerModal from './shared/GalleryImagePickerModal.svelte';
  import { portal } from '../lib/portal';
  import { getGallery, uploadDocumentMedia, type GalleryItem } from '../lib/bridge';

  interface BacklinkRef {
    id: string;
    kind: 'incoming' | 'outgoing' | 'mention' | 'word_heading' | 'word_mention';
    badge: string;
    label: string;
    nodeId?: string;
    anchorId?: string;
    wordQuery?: string;
  }

  interface Props {
    graph: StoryboardGraph;
    headingOptions: StoryboardHeadingOption[];
    documentPlainText?: string;
    focusNodeId?: string | null;
    onClearFocusNode?: () => void;
    onChange: (next: StoryboardGraph) => void;
    onJumpAnchor: (anchorText: string) => void;
    onSendToComment: (node: StoryboardNode) => void;
    onCycleMention?: (charName: string) => void;
    onNotify: (msg: string) => void;
    onClose: () => void;
  }

  let {
    graph,
    headingOptions,
    documentPlainText = '',
    focusNodeId = null,
    onClearFocusNode,
    onChange,
    onJumpAnchor,
    onSendToComment,
    onCycleMention,
    onNotify,
    onClose
  }: Props = $props();

  type FilterKey = 'all' | 'scene' | 'character' | 'image' | 'note' | 'unlinked';

  const NODE_W = 286;
  const PORT_Y_OFFSET = 54;
  const PIN_Y_OFFSET = 14;
  const EST_NODE_H = 310;
  const MIN_ZOOM = 0.3;
  const MAX_ZOOM = 1.8;
  const MIN_GROUP_W = 300;
  const MIN_GROUP_H = 240;

  let canvasEl = $state<HTMLDivElement | null>(null);
  let fileInputEl = $state<HTMLInputElement | null>(null);
  let uploadTargetNodeId = $state<string | null>(null);
  let canvasSize = $state({ w: 960, h: 600 });

  // View mode & filter
  let viewMode = $state<'canvas' | 'timeline'>('canvas');
  let activeFilter = $state<FilterKey>('all');
  let showMinimap = $state(true);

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
  let selectedNodeIds = $state<string[]>([]);
  const selectedNodeSet = $derived.by(() => new Set(selectedNodeIds));
  let traitDraftByNode = $state<Record<string, string>>({});
  let ctxMenu = $state<{ open: boolean; x: number; y: number; items: ContextMenuItem[] }>({
    open: false,
    x: 0,
    y: 0,
    items: []
  });
  let marquee = $state<{
    startClientX: number;
    startClientY: number;
    curClientX: number;
    curClientY: number;
    startWX: number;
    startWY: number;
    curWX: number;
    curWY: number;
    additive: boolean;
  } | null>(null);
  let stringLink = $state<{
    sourceIds: string[];
    curX: number;
    curY: number;
    hoverTargetId: string | null;
  } | null>(null);
  let panning = $state<{ startClientX: number; startClientY: number; origX: number; origY: number } | null>(null);
  let draggingNode = $state<{
    nodeId: string;
    startClientX: number;
    startClientY: number;
    origX: number;
    origY: number;
    liveX: number;
    liveY: number;
    dx: number;
    dy: number;
    groupIds: string[];
  } | null>(null);
  let draggingGroup = $state<{
    groupId: string;
    startClientX: number;
    startClientY: number;
    origX: number;
    origY: number;
    dx: number;
    dy: number;
    memberIds: string[];
  } | null>(null);
  let resizingGroup = $state<{
    groupId: string;
    startClientX: number;
    startClientY: number;
    origW: number;
    origH: number;
    liveW: number;
    liveH: number;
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

  // Phase 9: Bidirectional Cross-Referencing, @Mentions & Isolate Connected
  let expandedRefsNodeIds = $state<Record<string, boolean>>({});
  let isolatedNodeId = $state<string | null>(null);
  let pulsedNodeId = $state<string | null>(null);
  let pulseTimer: ReturnType<typeof setTimeout> | null = null;

  // Debounced Word plain-text snapshot (~300ms) so typing in Word never stalls Storyboard regex scans
  let debouncedDocPlainText = $state('');
  let docPlainTextTimer: ReturnType<typeof setTimeout> | null = null;
  $effect(() => {
    const raw = documentPlainText || '';
    if (docPlainTextTimer) clearTimeout(docPlainTextTimer);
    if (!raw) {
      debouncedDocPlainText = '';
      return;
    }
    docPlainTextTimer = setTimeout(() => {
      debouncedDocPlainText = raw;
      docPlainTextTimer = null;
    }, 300);
  });

  // In-memory Undo / Redo stack (up to 40 graph snapshots for accidental deletes / auto-layout)
  interface StoryboardSnapshot {
    scenes: StoryboardNode[];
    edges: StoryboardEdge[];
    groups: StoryboardGroup[];
  }
  const MAX_SB_UNDO = 40;
  let sbUndoStack = $state<StoryboardSnapshot[]>([]);
  let sbRedoStack = $state<StoryboardSnapshot[]>([]);
  let lastSbUndoPushAt = 0;

  function captureGraphSnapshot(): StoryboardSnapshot {
    return {
      scenes: structuredClone(graph.scenes),
      edges: structuredClone(graph.edges),
      groups: structuredClone(groupsList)
    };
  }

  function pushGraphUndo(coalesce = false) {
    const now = Date.now();
    if (coalesce && sbUndoStack.length > 0 && now - lastSbUndoPushAt < 450) {
      return;
    }
    lastSbUndoPushAt = coalesce ? now : 0;
    const snap = captureGraphSnapshot();
    const next = [...sbUndoStack, snap];
    sbUndoStack = next.length > MAX_SB_UNDO ? next.slice(next.length - MAX_SB_UNDO) : next;
    sbRedoStack = [];
  }

  function undoStoryboard() {
    if (sbUndoStack.length === 0) return;
    const prev = sbUndoStack[sbUndoStack.length - 1];
    sbUndoStack = sbUndoStack.slice(0, -1);
    const nextRedo = [...sbRedoStack, captureGraphSnapshot()];
    sbRedoStack = nextRedo.length > MAX_SB_UNDO ? nextRedo.slice(nextRedo.length - MAX_SB_UNDO) : nextRedo;
    lastSbUndoPushAt = 0;
    commitGraph(
      { scenes: structuredClone(prev.scenes), edges: structuredClone(prev.edges), groups: structuredClone(prev.groups) },
      { recordUndo: false }
    );
    onNotify('Undid storyboard change.');
  }

  function redoStoryboard() {
    if (sbRedoStack.length === 0) return;
    const nextSnap = sbRedoStack[sbRedoStack.length - 1];
    sbRedoStack = sbRedoStack.slice(0, -1);
    const nextUndo = [...sbUndoStack, captureGraphSnapshot()];
    sbUndoStack = nextUndo.length > MAX_SB_UNDO ? nextUndo.slice(nextUndo.length - MAX_SB_UNDO) : nextUndo;
    lastSbUndoPushAt = 0;
    commitGraph(
      { scenes: structuredClone(nextSnap.scenes), edges: structuredClone(nextSnap.edges), groups: structuredClone(nextSnap.groups) },
      { recordUndo: false }
    );
    onNotify('Redid storyboard change.');
  }

  interface MentionAutocompleteState {
    nodeId: string;
    blockIdx: number | null;
    query: string;
    startPos: number;
    endPos: number;
    x: number;
    y: number;
    activeIdx: number;
    targetEl: HTMLTextAreaElement;
  }
  let mentionMenu = $state<MentionAutocompleteState | null>(null);

  const MENTION_TYPE_ORDER: Record<StoryboardNodeType, number> = {
    character: 0,
    scene: 1,
    image: 2,
    note: 3
  };

  const mentionCandidates = $derived.by(() => {
    if (!mentionMenu) return [];
    const q = mentionMenu.query.trim().toLowerCase();
    return graph.scenes
      .filter((n) => n.id !== mentionMenu?.nodeId && n.title.trim().length > 0)
      .filter((n) => !q || n.title.toLowerCase().includes(q) || n.node_type.includes(q))
      .sort((a, b) => {
        const ta = MENTION_TYPE_ORDER[a.node_type] ?? 9;
        const tb = MENTION_TYPE_ORDER[b.node_type] ?? 9;
        if (ta !== tb) return ta - tb;
        return a.title.localeCompare(b.title);
      })
      .slice(0, 8);
  });

  function nodeFullSearchText(n: StoryboardNode): string {
    return [n.summary, ...(n.text_blocks ?? [])].filter(Boolean).join('\n');
  }

  function isWordChar(ch: string | undefined): boolean {
    if (!ch) return false;
    const code = ch.charCodeAt(0);
    return (
      (code >= 48 && code <= 57) || // 0-9
      (code >= 65 && code <= 90) || // A-Z
      (code >= 97 && code <= 122) || // a-z
      code === 95 // _
    );
  }

  /** Boundary-aware `@Title` check so `@Alice` never matches `@Al` and `@Act 10` never matches `@Act 1`. */
  function hasBoundaryMention(textLower: string, titleLower: string): boolean {
    const needle = `@${titleLower}`;
    let idx = textLower.indexOf(needle);
    while (idx !== -1) {
      const prev = idx > 0 ? textLower[idx - 1] : undefined;
      const next = textLower[idx + needle.length];
      if (!isWordChar(prev) && !isWordChar(next)) {
        return true;
      }
      idx = textLower.indexOf(needle, idx + 1);
    }
    return false;
  }

  // O(E) pre-indexed adjacency maps
  const edgesByNode = $derived.by(() => {
    const incomingByNodeId = new Map<string, StoryboardEdge[]>();
    const outgoingByNodeId = new Map<string, StoryboardEdge[]>();
    for (const e of graph.edges) {
      const inc = incomingByNodeId.get(e.target_id);
      if (inc) inc.push(e);
      else incomingByNodeId.set(e.target_id, [e]);
      const out = outgoingByNodeId.get(e.source_id);
      if (out) out.push(e);
      else outgoingByNodeId.set(e.source_id, [e]);
    }
    return { incomingByNodeId, outgoingByNodeId };
  });

  // Pre-computed per-node outgoing & incoming @mentions (replaces per-render O(N^2) calls in template)
  const mentionGraph = $derived.by(() => {
    const mentionsByNode = new Map<string, StoryboardNode[]>();
    const mentionedByNode = new Map<string, StoryboardNode[]>();
    const titledNodes: Array<{ node: StoryboardNode; titleLower: string }> = [];
    for (const n of graph.scenes) {
      const t = n.title.trim();
      if (t.length >= 2) {
        titledNodes.push({ node: n, titleLower: t.toLowerCase() });
      }
    }
    if (titledNodes.length === 0) return { mentionsByNode, mentionedByNode };

    for (const src of graph.scenes) {
      const txt = nodeFullSearchText(src);
      if (!txt.includes('@')) continue;
      const lower = txt.toLowerCase();
      for (const cand of titledNodes) {
        if (cand.node.id === src.id) continue;
        if (hasBoundaryMention(lower, cand.titleLower)) {
          const out = mentionsByNode.get(src.id);
          if (out) out.push(cand.node);
          else mentionsByNode.set(src.id, [cand.node]);

          const inc = mentionedByNode.get(cand.node.id);
          if (inc) inc.push(src);
          else mentionedByNode.set(cand.node.id, [src]);
        }
      }
    }
    return { mentionsByNode, mentionedByNode };
  });

  const backlinksByNode = $derived.by(() => {
    const map = new Map<string, BacklinkRef[]>();
    const byId = new Map(graph.scenes.map((n) => [n.id, n]));
    const { incomingByNodeId, outgoingByNodeId } = edgesByNode;
    const { mentionedByNode } = mentionGraph;
    const plain = debouncedDocPlainText;
    const hasPlain = plain.trim().length > 0;

    // Pre-index heading options for O(1) lookup
    const headingById = new Map(headingOptions.map((h) => [h.id, h]));
    const headingByLowerText = new Map(headingOptions.map((h) => [h.text.trim().toLowerCase(), h]));

    for (const n of graph.scenes) {
      const refs: BacklinkRef[] = [];

      // 1. Incoming strings (O(deg_in))
      const incoming = incomingByNodeId.get(n.id);
      if (incoming) {
        for (const e of incoming) {
          const src = byId.get(e.source_id);
          if (src) {
            refs.push({
              id: `in_${e.id}`,
              kind: 'incoming',
              badge: '← String',
              label: e.label.trim() ? `${src.title} (${e.label.trim()})` : src.title,
              nodeId: src.id
            });
          }
        }
      }

      // 2. Outgoing strings (O(deg_out))
      const outgoing = outgoingByNodeId.get(n.id);
      if (outgoing) {
        for (const e of outgoing) {
          const dst = byId.get(e.target_id);
          if (dst) {
            refs.push({
              id: `out_${e.id}`,
              kind: 'outgoing',
              badge: '→ String',
              label: e.label.trim() ? `${dst.title} (${e.label.trim()})` : dst.title,
              nodeId: dst.id
            });
          }
        }
      }

      // 3. @Title mentions inside other Storyboard cards (pre-computed boundary-aware)
      const mentioners = mentionedByNode.get(n.id);
      if (mentioners) {
        for (const other of mentioners) {
          refs.push({
            id: `at_${other.id}`,
            kind: 'mention',
            badge: '@ Card',
            label: other.title,
            nodeId: other.id
          });
        }
      }

      // 4. Linked Word heading
      const anchor = n.section_anchor.trim();
      if (anchor) {
        const matchedH = headingById.get(anchor) || headingByLowerText.get(anchor.toLowerCase());
        if (matchedH) {
          refs.push({
            id: `wh_${matchedH.id}`,
            kind: 'word_heading',
            badge: `§ H${matchedH.level}`,
            label: matchedH.text,
            anchorId: matchedH.id
          });
        }
      }

      // 5. Mentions in debounced Word document body text
      const tClean = n.title.trim();
      if (tClean.length >= 2 && hasPlain) {
        const esc = tClean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const re = new RegExp(`(?:@|\\b)${esc}\\b`, 'gi');
        let c = 0;
        while (re.exec(plain) !== null) {
          c += 1;
          if (c > 999) break;
        }
        if (c > 0) {
          refs.push({
            id: `wm_${n.id}`,
            kind: 'word_mention',
            badge: '📄 Word',
            label: `${c} mention${c === 1 ? '' : 's'} in document`,
            wordQuery: tClean
          });
        }
      }

      map.set(n.id, refs);
    }
    return map;
  });

  const isolatedNeighborSet = $derived.by(() => {
    if (!isolatedNodeId) return null;
    const set = new Set<string>([isolatedNodeId]);
    const incoming = edgesByNode.incomingByNodeId.get(isolatedNodeId);
    if (incoming) {
      for (const e of incoming) set.add(e.source_id);
    }
    const outgoing = edgesByNode.outgoingByNodeId.get(isolatedNodeId);
    if (outgoing) {
      for (const e of outgoing) set.add(e.target_id);
    }
    const outMentions = mentionGraph.mentionsByNode.get(isolatedNodeId);
    if (outMentions) {
      for (const m of outMentions) set.add(m.id);
    }
    const inMentions = mentionGraph.mentionedByNode.get(isolatedNodeId);
    if (inMentions) {
      for (const other of inMentions) set.add(other.id);
    }
    return set;
  });

  function centerOnNode(nodeId: string) {
    const target = graph.scenes.find((n) => n.id === nodeId);
    if (!target) return;
    viewMode = 'canvas';
    selectedNodeIds = [nodeId];
    const z = Math.max(0.75, Math.min(1.25, vp.zoom || 1));
    const nextX = Math.round(canvasSize.w / 2 - (target.x + NODE_W / 2) * z);
    const nextY = Math.round(canvasSize.h / 2 - (target.y + EST_NODE_H / 2) * z);
    vp = { x: nextX, y: nextY, zoom: z };
    commitGraph({ viewport: vp });
    pulsedNodeId = nodeId;
    if (pulseTimer) clearTimeout(pulseTimer);
    pulseTimer = setTimeout(() => {
      pulsedNodeId = null;
      pulseTimer = null;
    }, 1800);
  }

  $effect(() => {
    if (!focusNodeId) return;
    const id = focusNodeId;
    queueMicrotask(() => {
      centerOnNode(id);
      onClearFocusNode?.();
    });
  });

  function toggleRefsDrawer(nodeId: string) {
    expandedRefsNodeIds = {
      ...expandedRefsNodeIds,
      [nodeId]: !expandedRefsNodeIds[nodeId]
    };
  }

  function jumpToBacklink(ref: BacklinkRef) {
    if (ref.nodeId) {
      centerOnNode(ref.nodeId);
    } else if (ref.anchorId) {
      onJumpAnchor(ref.anchorId);
    } else if (ref.wordQuery && onCycleMention) {
      onCycleMention(ref.wordQuery);
    }
  }

  function relinkMissingHeading(node: StoryboardNode) {
    if (headingOptions.length === 0) {
      onNotify('Add H1/H2/H3 headings in your Word document first, then re-link.');
      return;
    }
    // Try best fuzzy title match first, otherwise focus the card's anchor dropdown
    const q = node.title.trim().toLowerCase();
    const best =
      headingOptions.find((h) => h.text.trim().toLowerCase() === q) ||
      headingOptions.find((h) => q.length >= 3 && h.text.toLowerCase().includes(q));
    if (best) {
      updateNode(node.id, { section_anchor: best.id });
      onNotify(`Re-linked "${node.title}" → "${best.text}".`);
      return;
    }
    const sel = canvasEl?.querySelector(`[data-sb-node-id="${node.id}"] .node-anchor-sel`) as HTMLSelectElement | null;
    if (sel) {
      sel.focus();
      onNotify('Choose the new heading from the dropdown below.');
    } else {
      updateNode(node.id, { section_anchor: headingOptions[0].id });
      onNotify(`Re-linked "${node.title}" → "${headingOptions[0].text}".`);
    }
  }

  function handleMentionTextareaInput(
    e: Event,
    node: StoryboardNode,
    blockIdx: number | null
  ) {
    const ta = e.currentTarget as HTMLTextAreaElement;
    const val = ta.value;
    if (blockIdx === null) {
      updateNode(node.id, { summary: val });
    } else {
      updateTextBoxInNode(node, blockIdx, val);
    }
    const pos = ta.selectionStart ?? val.length;
    const before = val.slice(0, pos);
    const m = /(?:^|[\s([{"'])@([A-Za-z0-9 _'-]{0,28})$/.exec(before);
    if (!m) {
      if (mentionMenu?.nodeId === node.id) mentionMenu = null;
      return;
    }
    const query = m[1];
    const startPos = pos - query.length - 1; // points to '@'
    const rect = ta.getBoundingClientRect();
    mentionMenu = {
      nodeId: node.id,
      blockIdx,
      query,
      startPos,
      endPos: pos,
      x: Math.max(12, Math.min(window.innerWidth - 260, rect.left + 10)),
      y: Math.min(window.innerHeight - 250, rect.bottom + 4),
      activeIdx: 0,
      targetEl: ta
    };
  }

  function applyMentionSelection(targetNode: StoryboardNode) {
    if (!mentionMenu) return;
    const { nodeId, blockIdx, startPos, endPos, targetEl } = mentionMenu;
    const srcNode = graph.scenes.find((n) => n.id === nodeId);
    if (!srcNode) {
      mentionMenu = null;
      return;
    }
    const curVal = blockIdx === null ? srcNode.summary : (srcNode.text_blocks?.[blockIdx] ?? '');
    const insertStr = `@${targetNode.title.trim()} `;
    const nextVal = curVal.slice(0, startPos) + insertStr + curVal.slice(endPos);
    if (blockIdx === null) {
      updateNode(nodeId, { summary: nextVal });
    } else {
      updateTextBoxInNode(srcNode, blockIdx, nextVal);
    }
    const nextCursor = startPos + insertStr.length;
    mentionMenu = null;
    queueMicrotask(() => {
      try {
        targetEl.focus();
        targetEl.setSelectionRange(nextCursor, nextCursor);
      } catch {
        // ignore
      }
    });
  }

  function handleMentionTextareaKeydown(e: KeyboardEvent) {
    if (!mentionMenu || mentionCandidates.length === 0) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      e.stopPropagation();
      mentionMenu = {
        ...mentionMenu,
        activeIdx: (mentionMenu.activeIdx + 1) % mentionCandidates.length
      };
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      e.stopPropagation();
      mentionMenu = {
        ...mentionMenu,
        activeIdx: (mentionMenu.activeIdx - 1 + mentionCandidates.length) % mentionCandidates.length
      };
    } else if (e.key === 'Enter' || e.key === 'Tab') {
      e.preventDefault();
      e.stopPropagation();
      const chosen = mentionCandidates[mentionMenu.activeIdx] || mentionCandidates[0];
      if (chosen) applyMentionSelection(chosen);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      mentionMenu = null;
    }
  }

  const groupsList = $derived.by(() => graph.groups || []);
  const selectedEdge = $derived.by(() => graph.edges.find((e) => e.id === selectedEdgeId) || null);

  // Type filter counts and visible subsets
  const filterCounts = $derived.by(() => {
    let scene = 0;
    let character = 0;
    let image = 0;
    let note = 0;
    let unlinked = 0;
    for (const n of graph.scenes) {
      if (n.node_type === 'scene') scene += 1;
      else if (n.node_type === 'character') character += 1;
      else if (n.node_type === 'image') image += 1;
      else if (n.node_type === 'note') note += 1;
      if (!n.section_anchor.trim()) unlinked += 1;
    }
    return { all: graph.scenes.length, scene, character, image, note, unlinked };
  });

  const filteredScenes = $derived.by(() => {
    if (activeFilter === 'all') return graph.scenes;
    if (activeFilter === 'unlinked') return graph.scenes.filter((n) => !n.section_anchor.trim());
    return graph.scenes.filter((n) => n.node_type === activeFilter);
  });

  const visibleNodeIdSet = $derived.by(() => new Set(filteredScenes.map((n) => n.id)));

  const filteredEdges = $derived.by(() =>
    graph.edges.filter((e) => visibleNodeIdSet.has(e.source_id) && visibleNodeIdSet.has(e.target_id))
  );

  // Live Character mention counts against debounced Word document plain text
  const characterMentionMap = $derived.by(() => {
    const counts = new Map<string, number>();
    const plain = debouncedDocPlainText;
    if (!plain.trim()) return counts;
    for (const n of graph.scenes) {
      if (n.node_type !== 'character') continue;
      const name = n.title.trim();
      if (name.length < 2) {
        counts.set(n.id, 0);
        continue;
      }
      const esc = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const re = new RegExp(`\\b${esc}\\b`, 'gi');
      let c = 0;
      while (re.exec(plain) !== null) {
        c += 1;
        if (c > 9999) break;
      }
      counts.set(n.id, c);
    }
    return counts;
  });

  // Sequenced horizontal timeline order (topological depth + left-to-right x tie-break)
  const timelineNodes = $derived.by(() => {
    const nodes = filteredScenes;
    if (nodes.length <= 1) return nodes;
    const idSet = new Set(nodes.map((n) => n.id));
    const inDeg = new Map<string, number>();
    const adj = new Map<string, string[]>();
    for (const n of nodes) {
      inDeg.set(n.id, 0);
      adj.set(n.id, []);
    }
    for (const e of graph.edges) {
      if (!idSet.has(e.source_id) || !idSet.has(e.target_id)) continue;
      adj.get(e.source_id)?.push(e.target_id);
      inDeg.set(e.target_id, (inDeg.get(e.target_id) || 0) + 1);
    }
    const depth = new Map<string, number>();
    const q: string[] = [];
    for (const n of nodes) {
      if ((inDeg.get(n.id) || 0) === 0) {
        depth.set(n.id, 0);
        q.push(n.id);
      }
    }
    while (q.length > 0) {
      const cur = q.shift()!;
      const d = depth.get(cur) || 0;
      for (const nxt of adj.get(cur) || []) {
        depth.set(nxt, Math.max(depth.get(nxt) ?? 0, d + 1));
        const rem = (inDeg.get(nxt) || 1) - 1;
        inDeg.set(nxt, rem);
        if (rem === 0) q.push(nxt);
      }
    }
    return [...nodes].sort((a, b) => {
      const da = depth.has(a.id) ? depth.get(a.id)! : 999;
      const db = depth.has(b.id) ? depth.get(b.id)! : 999;
      if (da !== db) return da - db;
      if (Math.abs(a.x - b.x) > 40) return a.x - b.x;
      return a.y - b.y;
    });
  });

  // Helper: live node position (reflects in-flight single/multi-node OR group drag immediately)
  function getNodePos(node: StoryboardNode): { x: number; y: number } {
    if (draggingNode) {
      if (draggingNode.nodeId === node.id) {
        return { x: draggingNode.liveX, y: draggingNode.liveY };
      }
      if (draggingNode.groupIds.includes(node.id)) {
        return { x: Math.round(node.x + draggingNode.dx), y: Math.round(node.y + draggingNode.dy) };
      }
    }
    if (draggingGroup && draggingGroup.memberIds.includes(node.id)) {
      return { x: Math.round(node.x + draggingGroup.dx), y: Math.round(node.y + draggingGroup.dy) };
    }
    return { x: node.x, y: node.y };
  }

  function getGroupRect(g: StoryboardGroup): { x: number; y: number; w: number; h: number } {
    const x = draggingGroup && draggingGroup.groupId === g.id ? Math.round(draggingGroup.origX + draggingGroup.dx) : g.x;
    const y = draggingGroup && draggingGroup.groupId === g.id ? Math.round(draggingGroup.origY + draggingGroup.dy) : g.y;
    const w = resizingGroup && resizingGroup.groupId === g.id ? resizingGroup.liveW : g.w;
    const h = resizingGroup && resizingGroup.groupId === g.id ? resizingGroup.liveH : g.h;
    return { x, y, w, h };
  }

  function nodesInsideGroup(g: StoryboardGroup): StoryboardNode[] {
    const r = getGroupRect(g);
    return graph.scenes.filter((n) => {
      const p = getNodePos(n);
      const cx = p.x + NODE_W / 2;
      const cy = p.y + 120;
      return cx >= r.x && cx <= r.x + r.w && cy >= r.y && cy <= r.y + r.h;
    });
  }

  function enclosingGroupForNode(node: StoryboardNode): StoryboardGroup | null {
    const cx = node.x + NODE_W / 2;
    const cy = node.y + 120;
    for (const g of groupsList) {
      if (cx >= g.x && cx <= g.x + g.w && cy >= g.y && cy <= g.y + g.h) {
        return g;
      }
    }
    return null;
  }

  // Mini-Map world bounds & coordinate mapper
  let dragRafId: number | null = null;
  let pendingPointerPt: { x: number; y: number } | null = null;
  let suppressNodeClickAfterDrag = false;

  const minimapData = $derived.by(() => {
    const W = 186;
    const H = 114;
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const n of graph.scenes) {
      minX = Math.min(minX, n.x);
      minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + NODE_W);
      maxY = Math.max(maxY, n.y + EST_NODE_H);
    }
    for (const g of groupsList) {
      minX = Math.min(minX, g.x);
      minY = Math.min(minY, g.y);
      maxX = Math.max(maxX, g.x + g.w);
      maxY = Math.max(maxY, g.y + g.h);
    }
    // Include current viewport in bounds so viewport frame stays visible
    const vpWorldX = -vp.x / vp.zoom;
    const vpWorldY = -vp.y / vp.zoom;
    const vpWorldW = canvasSize.w / vp.zoom;
    const vpWorldH = canvasSize.h / vp.zoom;
    if (!Number.isFinite(minX)) {
      minX = vpWorldX;
      minY = vpWorldY;
      maxX = vpWorldX + vpWorldW;
      maxY = vpWorldY + vpWorldH;
    } else {
      minX = Math.min(minX, vpWorldX);
      minY = Math.min(minY, vpWorldY);
      maxX = Math.max(maxX, vpWorldX + vpWorldW);
      maxY = Math.max(maxY, vpWorldY + vpWorldH);
    }
    const pad = 120;
    minX -= pad;
    minY -= pad;
    maxX += pad;
    maxY += pad;
    const spanW = Math.max(400, maxX - minX);
    const spanH = Math.max(260, maxY - minY);
    const scale = Math.min((W - 12) / spanW, (H - 12) / spanH);
    const offX = (W - spanW * scale) / 2;
    const offY = (H - spanH * scale) / 2;
    const toMini = (wx: number, wy: number) => ({
      x: offX + (wx - minX) * scale,
      y: offY + (wy - minY) * scale
    });
    return {
      W,
      H,
      minX,
      minY,
      scale,
      offX,
      offY,
      toMini,
      vpRect: {
        x: offX + (vpWorldX - minX) * scale,
        y: offY + (vpWorldY - minY) * scale,
        w: Math.max(10, vpWorldW * scale),
        h: Math.max(8, vpWorldH * scale)
      }
    };
  });

  function screenToWorld(clientX: number, clientY: number): { x: number; y: number } {
    const rect = canvasEl?.getBoundingClientRect();
    if (!rect) return { x: clientX, y: clientY };
    return {
      x: (clientX - rect.left - vp.x) / vp.zoom,
      y: (clientY - rect.top - vp.y) / vp.zoom
    };
  }

  function stringPath(x1: number, y1: number, x2: number, y2: number): string {
    const dist = Math.hypot(x2 - x1, y2 - y1);
    const sag = Math.min(72, Math.max(20, dist * 0.14));
    const cx = (x1 + x2) / 2;
    const cy = (y1 + y2) / 2 + sag;
    return `M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
  }

  function bezierPath(x1: number, y1: number, x2: number, y2: number): string {
    return stringPath(x1, y1, x2, y2);
  }

  function nodePinPoint(node: StoryboardNode): { x: number; y: number } {
    const p = getNodePos(node);
    return { x: p.x + NODE_W / 2, y: p.y + PIN_Y_OFFSET };
  }

  function edgeGeometry(edge: StoryboardEdge) {
    const src = graph.scenes.find((n) => n.id === edge.source_id);
    const dst = graph.scenes.find((n) => n.id === edge.target_id);
    if (!src || !dst) return null;
    const p1 = nodePinPoint(src);
    const p2 = nodePinPoint(dst);
    const dist = Math.hypot(p2.x - p1.x, p2.y - p1.y);
    const sag = Math.min(72, Math.max(20, dist * 0.14));
    const mx = (p1.x + p2.x) / 2;
    const my = (p1.y + p2.y) / 2 + sag * 0.5;
    return {
      path: stringPath(p1.x, p1.y, p2.x, p2.y),
      x1: p1.x,
      y1: p1.y,
      x2: p2.x,
      y2: p2.y,
      mx,
      my
    };
  }

  function imageUrlForNode(node: StoryboardNode): string {
    if (!node.image_filename) return '';
    const enc = encodeURIComponent(node.image_filename);
    return node.image_src_kind === 'gallery' ? `/gallery/${enc}` : `/media/${enc}`;
  }

  function commitGraph(
    next: Partial<StoryboardGraph>,
    opts?: { recordUndo?: boolean; coalesce?: boolean }
  ) {
    const hasGraphMutation =
      next.scenes !== undefined || next.edges !== undefined || next.groups !== undefined;
    if (hasGraphMutation && opts?.recordUndo !== false) {
      pushGraphUndo(Boolean(opts?.coalesce));
    }
    const mergedVp = next.viewport ?? vp;
    lastGraphVpKey = `${mergedVp.x},${mergedVp.y},${mergedVp.zoom}`;
    onChange({
      scenes: next.scenes ?? graph.scenes,
      edges: next.edges ?? graph.edges,
      groups: next.groups ?? groupsList,
      viewport: { ...mergedVp }
    });
  }

  // Group Frame CRUD (Act / Chapter clustering)
  const ACT_NAMES = ['Act I', 'Act II', 'Act III', 'Chapter 1', 'Chapter 2', 'Chapter 3'];
  const GROUP_COLORS = ['#6366F1', '#0EA5E9', '#10B981', '#F59E0B', '#EC4899', '#8B5CF6'];

  function addGroupFrame(atWorld?: { x: number; y: number }) {
    const rect = canvasEl?.getBoundingClientRect();
    const idx = groupsList.length;
    let x = 40 + idx * 420;
    let y = 30;
    if (atWorld) {
      x = Math.round(atWorld.x - 160);
      y = Math.round(atWorld.y - 40);
    } else if (rect) {
      const center = screenToWorld(rect.left + rect.width * 0.5, rect.top + rect.height * 0.45);
      x = Math.round(center.x - 340 + (idx % 3) * 28);
      y = Math.round(center.y - 230 + (idx % 3) * 28);
    }
    const nextGroup: StoryboardGroup = {
      id: `grp_${Date.now().toString(36)}_${idx + 1}`,
      title: ACT_NAMES[idx] ?? `Act ${idx + 1}`,
      x,
      y,
      w: 680,
      h: 460,
      color: GROUP_COLORS[idx % GROUP_COLORS.length]
    };
    commitGraph({ groups: [...groupsList, nextGroup] });
    onNotify(`Added "${nextGroup.title}" group frame — drag its header to move enclosed nodes together.`);
  }

  function updateGroup(groupId: string, patch: Partial<StoryboardGroup>) {
    commitGraph({
      groups: groupsList.map((g) => (g.id === groupId ? { ...g, ...patch } : g))
    });
  }

  function deleteGroup(groupId: string) {
    commitGraph({
      groups: groupsList.filter((g) => g.id !== groupId)
    });
  }

  function startGroupDrag(e: PointerEvent, g: StoryboardGroup) {
    if (e.button !== 0 || spacePressed) return;
    const target = e.target as HTMLElement | null;
    if (target?.closest('input, button, .cp-wrap')) return;
    e.stopPropagation();
    const enclosed = nodesInsideGroup(g).map((n) => n.id);
    draggingGroup = {
      groupId: g.id,
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: g.x,
      origY: g.y,
      dx: 0,
      dy: 0,
      memberIds: enclosed
    };
  }

  function startGroupResize(e: PointerEvent, g: StoryboardGroup) {
    if (e.button !== 0) return;
    e.stopPropagation();
    e.preventDefault();
    resizingGroup = {
      groupId: g.id,
      startClientX: e.clientX,
      startClientY: e.clientY,
      origW: g.w,
      origH: g.h,
      liveW: g.w,
      liveH: g.h
    };
  }

  function swapTimelineOrder(nodeId: string, dir: -1 | 1) {
    const ordered = timelineNodes;
    const idx = ordered.findIndex((n) => n.id === nodeId);
    const targetIdx = idx + dir;
    if (idx < 0 || targetIdx < 0 || targetIdx >= ordered.length) return;
    const a = ordered[idx];
    const b = ordered[targetIdx];
    const nextScenes = graph.scenes.map((n) => {
      if (n.id === a.id) return { ...n, x: b.x, y: b.y };
      if (n.id === b.id) return { ...n, x: a.x, y: a.y };
      return n;
    });
    commitGraph({ scenes: nextScenes });
  }

  function handleMinimapPointerDown(e: PointerEvent) {
    e.stopPropagation();
    const svg = e.currentTarget as SVGSVGElement;
    const rect = svg.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const mm = minimapData;
    const wx = mm.minX + (mx - mm.offX) / mm.scale;
    const wy = mm.minY + (my - mm.offY) / mm.scale;
    vp = {
      ...vp,
      x: Math.round(canvasSize.w / 2 - wx * vp.zoom),
      y: Math.round(canvasSize.h / 2 - wy * vp.zoom)
    };
    commitGraph({ viewport: vp });
  }

  // Offline Vector SVG & Raster PNG Export (zero base64 stored in SQLite)
  function escapeXml(s: string): string {
    return s
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&apos;');
  }

  function wrapLines(text: string, maxChars: number, maxLines: number): string[] {
    const words = text.trim().split(/\s+/).filter(Boolean);
    if (words.length === 0) return [];
    const lines: string[] = [];
    let cur = '';
    for (const w of words) {
      if (!cur) {
        cur = w;
      } else if (cur.length + 1 + w.length <= maxChars) {
        cur += ' ' + w;
      } else {
        lines.push(cur);
        cur = w;
        if (lines.length >= maxLines - 1) break;
      }
    }
    if (cur && lines.length < maxLines) lines.push(cur);
    return lines;
  }

  function buildStoryboardSvg(): { svg: string; width: number; height: number } {
    const cs = getComputedStyle(document.documentElement);
    const bgHex = cs.getPropertyValue('--bg').trim() || '#141720';
    const panelHex = cs.getPropertyValue('--panel').trim() || '#1e2230';
    const inkHex = cs.getPropertyValue('--ink').trim() || '#f1f5f9';
    const mutedHex = cs.getPropertyValue('--muted').trim() || '#94a3b8';
    const accentHex = cs.getPropertyValue('--accent').trim() || '#60a5fa';

    const nodes = filteredScenes;
    const edges = filteredEdges;
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const n of nodes) {
      minX = Math.min(minX, n.x);
      minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + NODE_W);
      maxY = Math.max(maxY, n.y + 230);
    }
    for (const g of groupsList) {
      minX = Math.min(minX, g.x);
      minY = Math.min(minY, g.y);
      maxX = Math.max(maxX, g.x + g.w);
      maxY = Math.max(maxY, g.y + g.h);
    }
    if (!Number.isFinite(minX)) {
      minX = 0;
      minY = 0;
      maxX = 800;
      maxY = 500;
    }
    const pad = 56;
    const ox = -minX + pad;
    const oy = -minY + pad;
    const width = Math.max(640, Math.round(maxX - minX + pad * 2));
    const height = Math.max(400, Math.round(maxY - minY + pad * 2));

    const parts: string[] = [];
    parts.push(
      `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`
    );
    parts.push(
      `<defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="${escapeXml(accentHex)}"/></marker></defs>`
    );
    parts.push(`<rect x="0" y="0" width="${width}" height="${height}" fill="${escapeXml(bgHex)}"/>`);

    // Groups
    for (const g of groupsList) {
      const gx = g.x + ox;
      const gy = g.y + oy;
      parts.push(
        `<rect x="${gx}" y="${gy}" width="${g.w}" height="${g.h}" rx="16" fill="${escapeXml(g.color)}" fill-opacity="0.08" stroke="${escapeXml(g.color)}" stroke-opacity="0.55" stroke-width="2" stroke-dasharray="6 4"/>`
      );
      parts.push(
        `<text x="${gx + 16}" y="${gy + 26}" fill="${escapeXml(g.color)}" font-family="system-ui, sans-serif" font-size="14" font-weight="700">${escapeXml(g.title)}</text>`
      );
    }

    // Edges
    for (const e of edges) {
      const src = nodes.find((n) => n.id === e.source_id);
      const dst = nodes.find((n) => n.id === e.target_id);
      if (!src || !dst) continue;
      const x1 = src.x + NODE_W + ox;
      const y1 = src.y + PORT_Y_OFFSET + oy;
      const x2 = dst.x + ox;
      const y2 = dst.y + PORT_Y_OFFSET + oy;
      const col = e.color || accentHex;
      parts.push(
        `<path d="${bezierPath(x1, y1, x2, y2)}" fill="none" stroke="${escapeXml(col)}" stroke-width="2.2" marker-end="url(#arr)"/>`
      );
      if (e.label.trim()) {
        const mx = (x1 + x2) / 2;
        const my = (y1 + y2) / 2;
        const lw = Math.max(46, e.label.length * 7 + 16);
        parts.push(
          `<rect x="${mx - lw / 2}" y="${my - 11}" width="${lw}" height="22" rx="11" fill="${escapeXml(panelHex)}" stroke="${escapeXml(col)}" stroke-width="1.2"/>`
        );
        parts.push(
          `<text x="${mx}" y="${my + 4}" text-anchor="middle" fill="${escapeXml(inkHex)}" font-family="system-ui, sans-serif" font-size="11" font-weight="600">${escapeXml(e.label.slice(0, 28))}</text>`
        );
      }
    }

    // Nodes
    for (const n of nodes) {
      const nx = n.x + ox;
      const ny = n.y + oy;
      const meta = NODE_TYPE_META[n.node_type] ?? NODE_TYPE_META.scene;
      const col = n.color || meta.color;
      const cardH = n.node_type === 'character' ? 228 : 196;
      parts.push(
        `<rect x="${nx}" y="${ny}" width="${NODE_W}" height="${cardH}" rx="12" fill="${escapeXml(panelHex)}" stroke="${escapeXml(col)}" stroke-opacity="0.55" stroke-width="1.5"/>`
      );
      parts.push(`<rect x="${nx}" y="${ny}" width="${NODE_W}" height="6" rx="3" fill="${escapeXml(col)}"/>`);
      parts.push(
        `<text x="${nx + 12}" y="${ny + 24}" fill="${escapeXml(col)}" font-family="system-ui, sans-serif" font-size="10" font-weight="700">${escapeXml(meta.label.toUpperCase())}</text>`
      );
      parts.push(
        `<text x="${nx + 12}" y="${ny + 45}" fill="${escapeXml(inkHex)}" font-family="system-ui, sans-serif" font-size="14" font-weight="700">${escapeXml(n.title.slice(0, 34))}</text>`
      );
      let cursorY = ny + 66;
      if (n.node_type === 'character') {
        const metaLine = [n.char_role && `Role: ${n.char_role}`, n.char_arc && `Arc: ${n.char_arc}`]
          .filter(Boolean)
          .join(' · ');
        if (metaLine) {
          parts.push(
            `<text x="${nx + 12}" y="${cursorY}" fill="${escapeXml(accentHex)}" font-family="system-ui, sans-serif" font-size="10.5">${escapeXml(metaLine.slice(0, 42))}</text>`
          );
          cursorY += 16;
        }
        if (n.char_traits.trim()) {
          parts.push(
            `<text x="${nx + 12}" y="${cursorY}" fill="${escapeXml(mutedHex)}" font-family="system-ui, sans-serif" font-size="10">${escapeXml(('Traits: ' + n.char_traits).slice(0, 44))}</text>`
          );
          cursorY += 16;
        }
      }
      const lines = wrapLines(n.summary, 38, 4);
      lines.forEach((line, li) => {
        parts.push(
          `<text x="${nx + 12}" y="${cursorY + li * 16}" fill="${escapeXml(mutedHex)}" font-family="system-ui, sans-serif" font-size="11.5">${escapeXml(line)}</text>`
        );
      });
      if (n.section_anchor.trim()) {
        const matched = headingOptions.find((h) => h.id === n.section_anchor);
        const secLbl = matched ? matched.text : n.section_anchor;
        parts.push(
          `<text x="${nx + 12}" y="${ny + cardH - 14}" fill="${escapeXml(accentHex)}" font-family="system-ui, sans-serif" font-size="10.5">↗ ${escapeXml(secLbl.slice(0, 36))}</text>`
        );
      }
    }

    parts.push('</svg>');
    return { svg: parts.join('\n'), width, height };
  }

  function exportStoryboardSvg() {
    const { svg } = buildStoryboardSvg();
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'juno-storyboard.svg';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    onNotify('Exported storyboard as SVG.');
  }

  function exportStoryboardPng() {
    const { svg, width, height } = buildStoryboardSvg();
    const scale = Math.min(2, Math.max(1, 3200 / Math.max(width, height)));
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      try {
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(width * scale);
        canvas.height = Math.round(height * scale);
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        ctx.scale(scale, scale);
        ctx.drawImage(img, 0, 0);
        canvas.toBlob((pngBlob) => {
          if (!pngBlob) return;
          const pngUrl = URL.createObjectURL(pngBlob);
          const a = document.createElement('a');
          a.href = pngUrl;
          a.download = 'juno-storyboard.png';
          a.click();
          setTimeout(() => URL.revokeObjectURL(pngUrl), 1000);
          onNotify('Exported storyboard as PNG.');
        }, 'image/png');
      } finally {
        URL.revokeObjectURL(url);
      }
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      onNotify('PNG export failed — try SVG export.');
    };
    img.src = url;
  }

  // Node CRUD
  function addNode(nodeType: StoryboardNodeType = 'scene', atWorld?: { x: number; y: number }) {
    const rect = canvasEl?.getBoundingClientRect();
    let x = 80;
    let y = 80;
    if (atWorld) {
      x = Math.round(atWorld.x - NODE_W / 2);
      y = Math.round(atWorld.y - 36);
    } else if (rect) {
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
      title: nodeType === 'character' ? `Character ${idx}` : nodeType === 'image' ? `Image ${idx}` : nodeType === 'note' ? `Note ${idx}` : `${typeLabel} ${idx}`,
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
      image_fit: 'cover',
      char_role: '',
      char_arc: '',
      char_traits: '',
      traits: [],
      text_blocks: []
    };
    selectedNodeIds = [nextNode.id];
    commitGraph({ scenes: [...graph.scenes, nextNode] });
  }

  function duplicateNodes(ids: string[]) {
    const idSet = new Set(ids);
    const sources = graph.scenes.filter((n) => idSet.has(n.id));
    if (sources.length === 0) return;
    const stamp = Date.now().toString(36);
    const copies: StoryboardNode[] = sources.map((n, i) => ({
      ...n,
      id: `sc_dup_${stamp}_${i + 1}`,
      title: `${n.title} (Copy)`,
      x: n.x + 34,
      y: n.y + 34,
      traits: [...(n.traits ?? [])],
      text_blocks: [...(n.text_blocks ?? [])]
    }));
    selectedNodeIds = copies.map((c) => c.id);
    commitGraph({ scenes: [...graph.scenes, ...copies] });
  }

  function deleteNodes(ids: string[]) {
    const delSet = new Set(ids);
    if (delSet.size === 0) return;
    if (selectedEdgeId) {
      const edge = graph.edges.find((e) => e.id === selectedEdgeId);
      if (edge && (delSet.has(edge.source_id) || delSet.has(edge.target_id))) {
        selectedEdgeId = null;
        edgePopoverPos = null;
      }
    }
    selectedNodeIds = selectedNodeIds.filter((id) => !delSet.has(id));
    if (isolatedNodeId && delSet.has(isolatedNodeId)) {
      isolatedNodeId = null;
    }
    let prunedRefs = false;
    const nextExpandedRefs: Record<string, boolean> = {};
    for (const [k, v] of Object.entries(expandedRefsNodeIds)) {
      if (delSet.has(k)) prunedRefs = true;
      else nextExpandedRefs[k] = v;
    }
    if (prunedRefs) {
      expandedRefsNodeIds = nextExpandedRefs;
    }
    if (stringLink) {
      const rem = stringLink.sourceIds.filter((id) => !delSet.has(id));
      stringLink = rem.length > 0 ? { ...stringLink, sourceIds: rem } : null;
    }
    commitGraph({
      scenes: graph.scenes.filter((n) => !delSet.has(n.id)),
      edges: graph.edges.filter((e) => !delSet.has(e.source_id) && !delSet.has(e.target_id))
    });
  }

  // Character Traits & Multi-Textbox helpers
  function addTraitToNode(node: StoryboardNode) {
    const draft = (traitDraftByNode[node.id] || '').trim();
    if (!draft) return;
    const nextTraits = [...(node.traits ?? []), draft].slice(0, 40);
    traitDraftByNode = { ...traitDraftByNode, [node.id]: '' };
    updateNode(node.id, { traits: nextTraits, char_traits: nextTraits.join(', ') });
  }

  function updateTraitInNode(node: StoryboardNode, idx: number, value: string) {
    const nextTraits = (node.traits ?? []).map((t, i) => (i === idx ? value : t));
    updateNode(node.id, { traits: nextTraits, char_traits: nextTraits.filter((t) => t.trim()).join(', ') });
  }

  function removeTraitFromNode(node: StoryboardNode, idx: number) {
    const nextTraits = (node.traits ?? []).filter((_, i) => i !== idx);
    updateNode(node.id, { traits: nextTraits, char_traits: nextTraits.join(', ') });
  }

  function addTextBoxToNode(node: StoryboardNode) {
    const nextBlocks = [...(node.text_blocks ?? []), ''].slice(0, 20);
    updateNode(node.id, { text_blocks: nextBlocks });
  }

  function updateTextBoxInNode(node: StoryboardNode, idx: number, value: string) {
    const nextBlocks = (node.text_blocks ?? []).map((b, i) => (i === idx ? value : b));
    updateNode(node.id, { text_blocks: nextBlocks });
  }

  function removeTextBoxFromNode(node: StoryboardNode, idx: number) {
    const nextBlocks = (node.text_blocks ?? []).filter((_, i) => i !== idx);
    updateNode(node.id, { text_blocks: nextBlocks });
  }

  // Multi-Select -> 1-Target String Linking
  function startStringLinkFrom(sourceIds: string[], clientX?: number, clientY?: number) {
    const valid = sourceIds.filter((id) => graph.scenes.some((n) => n.id === id));
    if (valid.length === 0) return;
    selectedEdgeId = null;
    edgePopoverPos = null;
    connecting = null;
    let cur = { x: 0, y: 0 };
    if (clientX !== undefined && clientY !== undefined) {
      cur = screenToWorld(clientX, clientY);
    } else {
      const first = graph.scenes.find((n) => n.id === valid[0]);
      if (first) {
        const p = nodePinPoint(first);
        cur = { x: p.x + 80, y: p.y + 40 };
      }
    }
    stringLink = {
      sourceIds: valid,
      curX: cur.x,
      curY: cur.y,
      hoverTargetId: null
    };
  }

  function finishStringLinkToTarget(targetId: string) {
    if (!stringLink) return;
    const sources = stringLink.sourceIds;
    stringLink = null;
    const existingPairs = new Set(graph.edges.map((e) => `${e.source_id}->${e.target_id}`));
    const stamp = Date.now().toString(36);
    const created: StoryboardEdge[] = [];
    sources.forEach((srcId, i) => {
      if (!srcId || srcId === targetId) return;
      const pair = `${srcId}->${targetId}`;
      if (existingPairs.has(pair)) return;
      existingPairs.add(pair);
      created.push({
        id: `edge_str_${stamp}_${i + 1}`,
        source_id: srcId,
        target_id: targetId,
        label: '',
        color: ''
      });
    });
    if (created.length > 0) {
      commitGraph({ edges: [...graph.edges, ...created] });
      const targetNode = graph.scenes.find((n) => n.id === targetId);
      onNotify(
        `Tied ${created.length} string${created.length === 1 ? '' : 's'} → "${targetNode?.title || 'Target'}".`
      );
    } else {
      onNotify('All selected nodes are already linked to that target.');
    }
  }

  // Right-Click Context Menus (Empty Canvas & Nodes)
  function handleCanvasContextMenu(e: MouseEvent) {
    e.preventDefault();
    if (stringLink) {
      stringLink = null;
      return;
    }
    const target = e.target as HTMLElement | null;
    if (target?.closest('.sb-node-card, .edge-popover, .sb-edge-group')) return;
    const worldPt = screenToWorld(e.clientX, e.clientY);
    ctxMenu = {
      open: true,
      x: e.clientX,
      y: e.clientY,
      items: [
        { type: 'header', label: 'Add at Cursor' },
        { icon: '🎬', label: 'Add Scene', action: () => addNode('scene', worldPt) },
        { icon: '👤', label: 'Add Character', action: () => addNode('character', worldPt) },
        { icon: '🖼', label: 'Add Image', action: () => addNode('image', worldPt) },
        { icon: '📝', label: 'Add Note', action: () => addNode('note', worldPt) },
        { type: 'divider' },
        { icon: '▢', label: 'Add Group', action: () => addGroupFrame(worldPt) }
      ]
    };
  }

  function handleNodeContextMenu(e: MouseEvent, node: StoryboardNode) {
    e.preventDefault();
    e.stopPropagation();
    if (stringLink) {
      stringLink = null;
      return;
    }
    if (!selectedNodeSet.has(node.id)) {
      selectedNodeIds = [node.id];
    }
    const activeIds = selectedNodeSet.has(node.id) ? [...selectedNodeIds] : [node.id];
    const multi = activeIds.length > 1;
    const cx = e.clientX;
    const cy = e.clientY;
    ctxMenu = {
      open: true,
      x: cx,
      y: cy,
      items: [
        {
          icon: '🧵',
          label: multi ? `Link ${activeIds.length} Strings to…` : 'Link String to…',
          accent: true,
          action: () => startStringLinkFrom(activeIds, cx, cy)
        },
        {
          icon: '🎯',
          label: isolatedNodeId === node.id ? 'Clear Isolate' : 'Isolate Connected',
          action: () => {
            isolatedNodeId = isolatedNodeId === node.id ? null : node.id;
          }
        },
        {
          icon: '⇄',
          label: 'Change Type',
          children: (['scene', 'character', 'image', 'note'] as StoryboardNodeType[]).map((t) => ({
            icon: t === node.node_type ? '✓' : '·',
            label: NODE_TYPE_META[t].label,
            action: () => {
              const idSet = new Set(activeIds);
              commitGraph({
                scenes: graph.scenes.map((n) => (idSet.has(n.id) ? { ...n, node_type: t } : n))
              });
            }
          }))
        },
        {
          icon: '⧉',
          label: multi ? `Duplicate (${activeIds.length})` : 'Duplicate',
          action: () => duplicateNodes(activeIds)
        },
        { type: 'divider' },
        {
          icon: '🗑',
          label: multi ? `Delete Selected (${activeIds.length})` : 'Delete Note',
          danger: true,
          action: () => deleteNodes(activeIds)
        }
      ]
    };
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
      image_fit: 'cover',
      char_role: '',
      char_arc: '',
      char_traits: '',
      traits: [],
      text_blocks: []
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
    const isTextPatch =
      patch.title !== undefined ||
      patch.summary !== undefined ||
      patch.text_blocks !== undefined ||
      patch.traits !== undefined;
    commitGraph(
      { scenes: graph.scenes.map((n) => (n.id === id ? { ...n, ...patch } : n)) },
      { coalesce: isTextPatch }
    );
  }

  function deleteNode(id: string) {
    deleteNodes([id]);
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

  // Cycle-Safe Auto-Layout + Enclosing Group Frame Sync
  function autoLayoutNodes() {
    if (graph.scenes.length === 0) return;

    // Record which nodes are currently enclosed by each Act/Chapter Group Frame
    const membersByGroupId = new Map<string, string[]>();
    for (const g of groupsList) {
      const members: string[] = [];
      for (const n of graph.scenes) {
        const cx = n.x + NODE_W / 2;
        const cy = n.y + EST_NODE_H / 2;
        if (cx >= g.x && cx <= g.x + g.w && cy >= g.y && cy <= g.y + g.h) {
          members.push(n.id);
        }
      }
      membersByGroupId.set(g.id, members);
    }

    // Topological depth assignment (no column-12 clamp)
    const inDeg = new Map<string, number>();
    const adj = new Map<string, string[]>();
    for (const n of graph.scenes) {
      inDeg.set(n.id, 0);
      adj.set(n.id, []);
    }
    for (const e of graph.edges) {
      if (!inDeg.has(e.source_id) || !inDeg.has(e.target_id)) continue;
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
        colOf.set(nxt, nextCol);
        const rem = (inDeg.get(nxt) || 1) - 1;
        inDeg.set(nxt, rem);
        if (rem === 0) queue.push(nxt);
      }
    }

    // BFS-layered depth assignment for cyclic / remaining unvisited nodes (no idx % 4 pile-up)
    const unvisited = graph.scenes.filter((n) => !colOf.has(n.id));
    if (unvisited.length > 0) {
      let baseCol = 0;
      for (const c of colOf.values()) {
        if (c + 1 > baseCol) baseCol = c + 1;
      }
      const unvisitedSet = new Set(unvisited.map((n) => n.id));
      while (unvisitedSet.size > 0) {
        // Pick the remaining cyclic node with the lowest remaining in-degree as the BFS root
        let seedId = '';
        let bestDeg = Infinity;
        for (const id of unvisitedSet) {
          const deg = inDeg.get(id) ?? 0;
          if (deg < bestDeg) {
            bestDeg = deg;
            seedId = id;
          }
        }
        if (!seedId) break;
        const bfsQ: string[] = [seedId];
        colOf.set(seedId, baseCol);
        unvisitedSet.delete(seedId);
        let maxComponentCol = baseCol;

        while (bfsQ.length > 0) {
          const cur = bfsQ.shift()!;
          const curCol = colOf.get(cur) ?? baseCol;
          for (const nxt of adj.get(cur) || []) {
            if (!unvisitedSet.has(nxt)) continue;
            const nextCol = curCol + 1;
            colOf.set(nxt, nextCol);
            if (nextCol > maxComponentCol) maxComponentCol = nextCol;
            unvisitedSet.delete(nxt);
            bfsQ.push(nxt);
          }
        }
        baseCol = maxComponentCol + 1;
      }
    }

    const colBuckets = new Map<number, StoryboardNode[]>();
    for (const n of graph.scenes) {
      const col = colOf.get(n.id) ?? 0;
      const arr = colBuckets.get(col) || [];
      arr.push(n);
      colBuckets.set(col, arr);
    }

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

    // Reposition & resize enclosing Act/Chapter Group Frames to wrap their moved member nodes
    const nextPosById = new Map(nextScenes.map((n) => [n.id, n]));
    const nextGroups = groupsList.map((g) => {
      const members = membersByGroupId.get(g.id) || [];
      if (members.length === 0) return g;
      let minX = Infinity;
      let minY = Infinity;
      let maxX = -Infinity;
      let maxY = -Infinity;
      for (const mId of members) {
        const mn = nextPosById.get(mId);
        if (!mn) continue;
        minX = Math.min(minX, mn.x);
        minY = Math.min(minY, mn.y);
        maxX = Math.max(maxX, mn.x + NODE_W);
        maxY = Math.max(maxY, mn.y + EST_NODE_H);
      }
      if (!Number.isFinite(minX)) return g;
      const padX = 36;
      const padTop = 64;
      const padBottom = 36;
      return {
        ...g,
        x: Math.round(minX - padX),
        y: Math.round(minY - padTop),
        w: Math.max(MIN_GROUP_W, Math.round(maxX - minX + padX * 2)),
        h: Math.max(MIN_GROUP_H, Math.round(maxY - minY + padTop + padBottom))
      };
    });

    commitGraph({ scenes: nextScenes, groups: nextGroups });
    requestAnimationFrame(() => fitToView(nextScenes));
  }

  function fitToView(customNodes?: StoryboardNode[]) {
    const nodes = customNodes ?? graph.scenes;
    const rect = canvasEl?.getBoundingClientRect();
    if (!rect || (nodes.length === 0 && groupsList.length === 0)) {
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
    for (const g of groupsList) {
      minX = Math.min(minX, g.x);
      minY = Math.min(minY, g.y);
      maxX = Math.max(maxX, g.x + g.w);
      maxY = Math.max(maxY, g.y + g.h);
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
    const target = e.target as HTMLElement | null;
    if (stringLink && e.button === 0 && !target?.closest('.sb-node-card')) {
      stringLink = null;
      return;
    }
    const clickedOnInteractive = Boolean(
      target?.closest(
        '.sb-node-card, .edge-popover, .sb-group-head, .sb-group-resize, .sb-minimap, .sb-empty-card, button, input, textarea, select, a'
      )
    );
    if (!clickedOnInteractive && e.button === 0 && e.shiftKey && !spacePressed) {
      e.preventDefault();
      const wPt = screenToWorld(e.clientX, e.clientY);
      marquee = {
        startClientX: e.clientX,
        startClientY: e.clientY,
        curClientX: e.clientX,
        curClientY: e.clientY,
        startWX: wPt.x,
        startWY: wPt.y,
        curWX: wPt.x,
        curWY: wPt.y,
        additive: e.ctrlKey || e.metaKey
      };
      canvasEl?.setPointerCapture?.(e.pointerId);
      return;
    }

    const shouldPan = e.button === 1 || (spacePressed && e.button === 0) || (!clickedOnInteractive && e.button === 0);

    if (!shouldPan) return;
    if (e.button === 1) e.preventDefault();
    if (!clickedOnInteractive && e.button === 0 && !e.shiftKey && !e.ctrlKey && !e.metaKey) {
      selectedNodeIds = [];
      if (isolatedNodeId) isolatedNodeId = null;
      if (mentionMenu) mentionMenu = null;
    }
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

  function handleNodeCardClick(e: MouseEvent, node: StoryboardNode) {
    if (suppressNodeClickAfterDrag) {
      suppressNodeClickAfterDrag = false;
      e.stopPropagation();
      return;
    }
    if (stringLink) {
      e.preventDefault();
      e.stopPropagation();
      finishStringLinkToTarget(node.id);
      return;
    }
    const target = e.target as HTMLElement | null;
    if (target?.closest('input, textarea, select, button, .cp-wrap')) {
      if (!selectedNodeSet.has(node.id)) selectedNodeIds = [node.id];
      return;
    }
    e.stopPropagation();
    if (e.shiftKey || e.ctrlKey || e.metaKey) {
      if (selectedNodeSet.has(node.id)) {
        selectedNodeIds = selectedNodeIds.filter((id) => id !== node.id);
      } else {
        selectedNodeIds = [...selectedNodeIds, node.id];
      }
    } else {
      selectedNodeIds = [node.id];
    }
  }

  function startNodeDrag(e: PointerEvent, node: StoryboardNode) {
    if (e.button !== 0 || spacePressed) return;
    if (stringLink) {
      e.stopPropagation();
      return;
    }
    const target = e.target as HTMLElement | null;
    if (target?.closest('input, textarea, select, button, a, .cp-wrap, .node-port, .img-overlay-tools')) return;
    e.stopPropagation();
    e.preventDefault();
    selectedEdgeId = null;
    edgePopoverPos = null;
    let groupIds: string[];
    if (e.shiftKey || e.ctrlKey || e.metaKey) {
      return;
    } else if (selectedNodeSet.has(node.id) && selectedNodeIds.length > 1) {
      groupIds = [...selectedNodeIds];
    } else {
      selectedNodeIds = [node.id];
      groupIds = [node.id];
    }
    draggingNode = {
      nodeId: node.id,
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: node.x,
      origY: node.y,
      liveX: node.x,
      liveY: node.y,
      dx: 0,
      dy: 0,
      groupIds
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

  function flushPendingPointerMove() {
    dragRafId = null;
    const pt = pendingPointerPt;
    if (!pt) return;
    pendingPointerPt = null;

    if (panning) {
      vp = {
        ...vp,
        x: Math.round(panning.origX + (pt.x - panning.startClientX)),
        y: Math.round(panning.origY + (pt.y - panning.startClientY))
      };
      return;
    }

    if (draggingNode) {
      const dx = (pt.x - draggingNode.startClientX) / vp.zoom;
      const dy = (pt.y - draggingNode.startClientY) / vp.zoom;
      draggingNode = {
        ...draggingNode,
        dx,
        dy,
        liveX: Math.round(draggingNode.origX + dx),
        liveY: Math.round(draggingNode.origY + dy)
      };
      return;
    }

    if (draggingGroup) {
      const dx = (pt.x - draggingGroup.startClientX) / vp.zoom;
      const dy = (pt.y - draggingGroup.startClientY) / vp.zoom;
      draggingGroup = { ...draggingGroup, dx, dy };
      return;
    }

    if (resizingGroup) {
      const dw = (pt.x - resizingGroup.startClientX) / vp.zoom;
      const dh = (pt.y - resizingGroup.startClientY) / vp.zoom;
      resizingGroup = {
        ...resizingGroup,
        liveW: Math.max(MIN_GROUP_W, Math.round(resizingGroup.origW + dw)),
        liveH: Math.max(MIN_GROUP_H, Math.round(resizingGroup.origH + dh))
      };
      return;
    }
  }

  function handleWindowPointerMove(e: PointerEvent) {
    if (marquee) {
      const wPt = screenToWorld(e.clientX, e.clientY);
      marquee = {
        ...marquee,
        curClientX: e.clientX,
        curClientY: e.clientY,
        curWX: wPt.x,
        curWY: wPt.y
      };
      return;
    }

    if (stringLink) {
      const pt = screenToWorld(e.clientX, e.clientY);
      const elAtPt = document.elementFromPoint(e.clientX, e.clientY) as HTMLElement | null;
      const cardEl = elAtPt?.closest('[data-sb-node-id]') as HTMLElement | null;
      const candId = cardEl?.getAttribute('data-sb-node-id') || null;
      const validHover = candId && !stringLink.sourceIds.includes(candId) ? candId : null;
      stringLink = {
        ...stringLink,
        curX: pt.x,
        curY: pt.y,
        hoverTargetId: validHover
      };
      return;
    }

    if (panning || draggingNode || draggingGroup || resizingGroup) {
      pendingPointerPt = { x: e.clientX, y: e.clientY };
      if (dragRafId === null) {
        dragRafId = requestAnimationFrame(flushPendingPointerMove);
      }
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
    if (dragRafId !== null) {
      cancelAnimationFrame(dragRafId);
      dragRafId = null;
    }
    if (pendingPointerPt) {
      flushPendingPointerMove();
    }
    if (marquee) {
      const mq = marquee;
      marquee = null;
      const x1 = Math.min(mq.startWX, mq.curWX);
      const y1 = Math.min(mq.startWY, mq.curWY);
      const x2 = Math.max(mq.startWX, mq.curWX);
      const y2 = Math.max(mq.startWY, mq.curWY);
      if (x2 - x1 > 6 || y2 - y1 > 6) {
        const hitIds = filteredScenes
          .filter((n) => n.x + NODE_W >= x1 && n.x <= x2 && n.y + EST_NODE_H >= y1 && n.y <= y2)
          .map((n) => n.id);
        selectedNodeIds = mq.additive
          ? Array.from(new Set([...selectedNodeIds, ...hitIds]))
          : hitIds;
      }
    }
    if (panning) {
      panning = null;
      commitGraph({ viewport: vp });
    }
    if (draggingNode) {
      const finished = draggingNode;
      draggingNode = null;
      const rdx = Math.round((e.clientX - finished.startClientX) / vp.zoom);
      const rdy = Math.round((e.clientY - finished.startClientY) / vp.zoom);
      if (Math.abs(rdx) > 2 || Math.abs(rdy) > 2) {
        suppressNodeClickAfterDrag = true;
      }
      if (rdx !== 0 || rdy !== 0) {
        const gSet = new Set(finished.groupIds);
        commitGraph({
          scenes: graph.scenes.map((n) => (gSet.has(n.id) ? { ...n, x: n.x + rdx, y: n.y + rdy } : n))
        });
      }
    }
    if (draggingGroup) {
      const dg = draggingGroup;
      draggingGroup = null;
      const rdx = Math.round(dg.dx);
      const rdy = Math.round(dg.dy);
      if (rdx !== 0 || rdy !== 0) {
        const memSet = new Set(dg.memberIds);
        const nextGroups = groupsList.map((g) =>
          g.id === dg.groupId ? { ...g, x: dg.origX + rdx, y: dg.origY + rdy } : g
        );
        const nextScenes =
          memSet.size > 0
            ? graph.scenes.map((n) => (memSet.has(n.id) ? { ...n, x: n.x + rdx, y: n.y + rdy } : n))
            : graph.scenes;
        commitGraph({ groups: nextGroups, scenes: nextScenes });
      }
    }
    if (resizingGroup) {
      const rg = resizingGroup;
      resizingGroup = null;
      if (rg.liveW !== rg.origW || rg.liveH !== rg.origH) {
        updateGroup(rg.groupId, { w: rg.liveW, h: rg.liveH });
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
    const mod = e.ctrlKey || e.metaKey;
    if (mod && !e.altKey && !isEditing) {
      const low = e.key.toLowerCase();
      if (low === 'z' && !e.shiftKey) {
        if (sbUndoStack.length > 0) {
          e.preventDefault();
          undoStoryboard();
        }
        return;
      }
      if (low === 'y' || (low === 'z' && e.shiftKey)) {
        if (sbRedoStack.length > 0) {
          e.preventDefault();
          redoStoryboard();
        }
        return;
      }
    }
    if (e.code === 'Space' && !isEditing) {
      spacePressed = true;
    } else if (e.key === 'Escape') {
      selectedEdgeId = null;
      edgePopoverPos = null;
      connecting = null;
      stringLink = null;
      marquee = null;
      isolatedNodeId = null;
      mentionMenu = null;
      ctxMenu = { ...ctxMenu, open: false };
    } else if ((e.key === 'Delete' || e.key === 'Backspace') && !isEditing) {
      if (selectedEdgeId) {
        deleteEdge(selectedEdgeId);
      } else if (selectedNodeIds.length > 0) {
        deleteNodes(selectedNodeIds);
      }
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

  function updateCanvasMetrics() {
    const rect = canvasEl?.getBoundingClientRect();
    if (rect && rect.width > 0 && rect.height > 0) {
      canvasSize = { w: Math.round(rect.width), h: Math.round(rect.height) };
    }
  }

  onMount(() => {
    updateCanvasMetrics();
    window.addEventListener('pointermove', handleWindowPointerMove);
    window.addEventListener('pointerup', handleWindowPointerUp);
    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    window.addEventListener('resize', updateCanvasMetrics);
  });

  onDestroy(() => {
    if (wheelSaveTimer) clearTimeout(wheelSaveTimer);
    if (pulseTimer) clearTimeout(pulseTimer);
    if (docPlainTextTimer) clearTimeout(docPlainTextTimer);
    if (dragRafId !== null) cancelAnimationFrame(dragRafId);
    window.removeEventListener('pointermove', handleWindowPointerMove);
    window.removeEventListener('pointerup', handleWindowPointerUp);
    window.removeEventListener('keydown', handleKeyDown);
    window.removeEventListener('keyup', handleKeyUp);
    window.removeEventListener('resize', updateCanvasMetrics);
  });
</script>

<section class="sb-workspace no-print" aria-label="Storyboard Workflow Node Canvas">
  <!-- Compact Theme-Reflective Toolbar -->
  <header class="sb-toolbar hairline-b">
    <div class="sb-tb-left">
      <button type="button" class="orange-pop-cta sb-primary-btn" onclick={() => addNode('scene')} title="Add a new Scene node (or right-click canvas for all types)">
        + Node
      </button>
      <button type="button" class="sb-tb-btn inner-fill" onclick={() => addGroupFrame()} title="Add a draggable Act / Chapter group frame">
        + Group
      </button>
      {#if selectedNodeIds.length > 0 && viewMode === 'canvas'}
        <button
          type="button"
          class="sb-tb-btn inner-fill sb-link-pill"
          class:active={Boolean(stringLink)}
          onclick={() => (stringLink ? (stringLink = null) : startStringLinkFrom(selectedNodeIds))}
          title="Tie corkboard strings from all selected nodes to one target node"
        >
          🧵 Link ({selectedNodeIds.length})
        </button>
      {/if}
      <button
        type="button"
        class="sb-tb-btn inner-fill"
        disabled={sbUndoStack.length === 0}
        onclick={undoStoryboard}
        title="Undo storyboard change (Ctrl+Z)"
        aria-label="Undo storyboard change"
      >
        ↶
      </button>
      <button
        type="button"
        class="sb-tb-btn inner-fill"
        disabled={sbRedoStack.length === 0}
        onclick={redoStoryboard}
        title="Redo storyboard change (Ctrl+Y)"
        aria-label="Redo storyboard change"
      >
        ↷
      </button>
      <button
        type="button"
        class="sb-tb-btn inner-fill"
        onclick={syncFromOutline}
        title="Auto-create missing Scene nodes from Word H1/H2 headings"
      >
        Sync Outline
      </button>

      <!-- Canvas <-> Horizontal Timeline Toggle -->
      <div class="sb-seg inner-fill" role="group" aria-label="Storyboard view mode">
        <button
          type="button"
          class="sb-seg-btn"
          class:active={viewMode === 'canvas'}
          onclick={() => {
            viewMode = 'canvas';
            requestAnimationFrame(updateCanvasMetrics);
          }}
          title="Freeform Bezier node canvas"
        >
          Canvas
        </button>
        <button
          type="button"
          class="sb-seg-btn"
          class:active={viewMode === 'timeline'}
          onclick={() => (viewMode = 'timeline')}
          title="Sequenced horizontal plot timeline"
        >
          Timeline
        </button>
      </div>
    </div>

    <!-- Type Filter Buttons -->
    <div class="sb-tb-center" role="group" aria-label="Filter storyboard nodes">
      <button type="button" class="sb-flt-btn" class:active={activeFilter === 'all'} onclick={() => (activeFilter = 'all')} title="Show all nodes">
        All <span class="sb-flt-cnt">{filterCounts.all}</span>
      </button>
      <button type="button" class="sb-flt-btn" class:active={activeFilter === 'scene'} onclick={() => (activeFilter = 'scene')} title="Show Scene nodes">
        Scenes <span class="sb-flt-cnt">{filterCounts.scene}</span>
      </button>
      <button type="button" class="sb-flt-btn" class:active={activeFilter === 'character'} onclick={() => (activeFilter = 'character')} title="Show Character nodes">
        Characters <span class="sb-flt-cnt">{filterCounts.character}</span>
      </button>
      <button type="button" class="sb-flt-btn" class:active={activeFilter === 'image'} onclick={() => (activeFilter = 'image')} title="Show Image nodes">
        Images <span class="sb-flt-cnt">{filterCounts.image}</span>
      </button>
      <button type="button" class="sb-flt-btn" class:active={activeFilter === 'note'} onclick={() => (activeFilter = 'note')} title="Show Note nodes">
        Notes <span class="sb-flt-cnt">{filterCounts.note}</span>
      </button>
      <button type="button" class="sb-flt-btn" class:active={activeFilter === 'unlinked'} onclick={() => (activeFilter = 'unlinked')} title="Show nodes not linked to a Word heading">
        Unlinked <span class="sb-flt-cnt">{filterCounts.unlinked}</span>
      </button>
    </div>

    <div class="sb-tb-right">
      {#if viewMode === 'canvas'}
        <button type="button" class="sb-tb-btn inner-fill" onclick={autoLayoutNodes} title="Arrange connected nodes neatly left-to-right">
          Layout
        </button>
        <button type="button" class="sb-tb-btn inner-fill" onclick={() => fitToView()} title="Fit all nodes and groups into view">
          Fit
        </button>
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
      {/if}

      <div class="sb-exp-group" role="group" aria-label="Export storyboard">
        <button type="button" class="sb-tb-btn inner-fill" onclick={exportStoryboardSvg} title="Export storyboard as vector SVG">
          SVG
        </button>
        <button type="button" class="sb-tb-btn inner-fill" onclick={exportStoryboardPng} title="Export storyboard as crisp PNG">
          PNG
        </button>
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

  {#if viewMode === 'timeline'}
    <!-- Sequenced Horizontal Plot Timeline View -->
    <div class="sb-timeline-wrap" aria-label="Horizontal Storyboard Timeline">
      {#if timelineNodes.length === 0}
        <div class="sb-empty-card inner-fill">
          <strong class="sb-empty-title font-juno-serif">
            {graph.scenes.length === 0 ? 'Visual Storyboard Timeline' : 'No nodes match this filter'}
          </strong>
          <p class="sb-empty-desc">
            {graph.scenes.length === 0
              ? 'Add scenes, characters, or plot beats to sequence your narrative along the horizontal timeline.'
              : 'Switch back to All or add a matching node to inspect it on the timeline.'}
          </p>
          {#if graph.scenes.length === 0}
            <button type="button" class="orange-pop-cta sb-primary-btn" onclick={() => addNode('scene')}>+ Create First Node</button>
          {:else}
            <button type="button" class="sb-tb-btn inner-fill" onclick={() => (activeFilter = 'all')}>Show All</button>
          {/if}
        </div>
      {:else}
        <div class="sb-tl-track">
          <div class="sb-tl-rail" aria-hidden="true"></div>
          {#each timelineNodes as node, tIdx (node.id)}
            {@const typeMeta = NODE_TYPE_META[node.node_type] ?? NODE_TYPE_META.scene}
            {@const accent = node.color || typeMeta.color}
            {@const imgUrl = imageUrlForNode(node)}
            {@const groupOwner = enclosingGroupForNode(node)}
            {@const isLinked = node.section_anchor.trim().length > 0}
            {@const matchedHeading = isLinked
              ? (headingOptions.find((h) => h.id === node.section_anchor) || headingOptions.find((h) => h.text.trim().toLowerCase() === node.section_anchor.trim().toLowerCase()))
              : undefined}
            {@const mentions = node.node_type === 'character' ? (characterMentionMap.get(node.id) ?? 0) : 0}

            <article class="sb-tl-card" style="--node-accent: {accent};">
              <div class="sb-tl-dot" style="background: {accent};">{String(tIdx + 1).padStart(2, '0')}</div>
              <div class="sb-tl-card-top">
                <span class="sb-tl-type" style="color: {accent};">{typeMeta.label}</span>
                {#if groupOwner}
                  <span class="sb-tl-group" style="border-color: {groupOwner.color}; color: {groupOwner.color};">
                    {groupOwner.title}
                  </span>
                {/if}
                <div class="sb-tl-order">
                  <button
                    type="button"
                    class="sb-tl-mv"
                    disabled={tIdx === 0}
                    title="Move earlier in timeline"
                    aria-label="Move earlier"
                    onclick={() => swapTimelineOrder(node.id, -1)}
                  >←</button>
                  <button
                    type="button"
                    class="sb-tl-mv"
                    disabled={tIdx === timelineNodes.length - 1}
                    title="Move later in timeline"
                    aria-label="Move later"
                    onclick={() => swapTimelineOrder(node.id, 1)}
                  >→</button>
                </div>
              </div>

              <input
                type="text"
                class="node-title-inp sb-tl-title"
                value={node.title}
                placeholder="Beat title…"
                aria-label="Timeline node title"
                oninput={(e) => updateNode(node.id, { title: (e.currentTarget as HTMLInputElement).value })}
              />

              {#if imgUrl}
                <div class="sb-tl-thumb">
                  <img src={imgUrl} alt={node.title} style="object-fit: {node.image_fit}; object-position: center;" />
                </div>
              {/if}

              {#if node.node_type === 'character'}
                <div class="char-profile-box">
                  <div class="char-row-2">
                    <input
                      type="text"
                      class="char-inp"
                      placeholder="Role"
                      value={node.char_role}
                      oninput={(e) => updateNode(node.id, { char_role: (e.currentTarget as HTMLInputElement).value })}
                    />
                    <input
                      type="text"
                      class="char-inp"
                      placeholder="Arc"
                      value={node.char_arc}
                      oninput={(e) => updateNode(node.id, { char_arc: (e.currentTarget as HTMLInputElement).value })}
                    />
                  </div>
                  <div class="char-mention-row">
                    <input
                      type="text"
                      class="char-inp"
                      placeholder="Traits"
                      value={node.char_traits}
                      oninput={(e) => updateNode(node.id, { char_traits: (e.currentTarget as HTMLInputElement).value })}
                    />
                    <button
                      type="button"
                      class="char-mention-btn"
                      disabled={mentions === 0 || !onCycleMention}
                      title={mentions > 0 ? `Cycle through ${mentions} mentions of "${node.title}" in Word` : 'No mentions found in active Word document'}
                      onclick={() => onCycleMention?.(node.title.trim())}
                    >
                      {mentions} {mentions === 1 ? 'hit' : 'hits'}
                    </button>
                  </div>
                </div>
              {/if}

              <textarea
                class="node-desc sb-tl-desc"
                rows="3"
                placeholder="Plot beat summary… (type @ to mention a node)"
                value={node.summary}
                oninput={(e) => handleMentionTextareaInput(e, node, null)}
                onkeydown={handleMentionTextareaKeydown}
              ></textarea>

              {#if isLinked && !matchedHeading}
                <div class="broken-link-bar">
                  <span class="broken-chip">⚠ Missing heading</span>
                  <button type="button" class="broken-act" onclick={() => relinkMissingHeading(node)}>Re-link</button>
                  <button type="button" class="broken-act" onclick={() => updateNode(node.id, { section_anchor: '' })}>Unlink</button>
                </div>
              {/if}

              <div class="sb-tl-tension">
                <span class="sb-tl-t-lbl">Tension {node.anticipation}/10</span>
                <input
                  type="range"
                  min="1"
                  max="10"
                  value={node.anticipation}
                  class="sb-tl-t-slider"
                  aria-label="Tension level"
                  oninput={(e) => updateNode(node.id, { anticipation: Number((e.currentTarget as HTMLInputElement).value) })}
                />
              </div>

              <div class="sb-tl-foot">
                <button
                  type="button"
                  class="node-cmt-btn"
                  title="Send as Word margin comment"
                  onclick={() => onSendToComment(node)}
                >💬</button>
                <button
                  type="button"
                  class="node-goto-btn"
                  disabled={!isLinked}
                  title={isLinked ? `Jump to "${matchedHeading?.text || node.section_anchor}"` : 'Unlinked'}
                  onclick={() => {
                    if (isLinked) onJumpAnchor(matchedHeading?.id || node.section_anchor);
                  }}
                >
                  {isLinked ? 'Go →' : 'Unlinked'}
                </button>
              </div>
            </article>
          {/each}
        </div>
      {/if}
    </div>
  {:else}
  <!-- Infinite Dot-Grid Pan/Zoom Canvas -->
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <div
    bind:this={canvasEl}
    class="sb-canvas"
    class:is-panning={Boolean(panning)}
    class:space-pan={spacePressed && !panning}
    class:is-string-linking={Boolean(stringLink)}
    role="application"
    aria-label="Infinite Storyboard Workflow Node Canvas"
    style="background-size: {Math.max(10, 24 * vp.zoom)}px {Math.max(10, 24 * vp.zoom)}px; background-position: {vp.x}px {vp.y}px;"
    onpointerdown={handleCanvasPointerDown}
    oncontextmenu={handleCanvasContextMenu}
    onwheel={handleCanvasWheel}
  >
    {#if stringLink}
      <div class="sb-string-banner aerogel-rain" role="status">
        <span>🧵 Click one target node to tie {stringLink.sourceIds.length} string{stringLink.sourceIds.length === 1 ? '' : 's'} · Esc or Right-Click to cancel</span>
        <button type="button" class="sb-tb-btn inner-fill" onclick={() => (stringLink = null)}>Cancel</button>
      </div>
    {/if}

    {#if marquee && canvasEl}
      {@const cr = canvasEl.getBoundingClientRect()}
      {@const ml = Math.min(marquee.startClientX, marquee.curClientX) - cr.left}
      {@const mt = Math.min(marquee.startClientY, marquee.curClientY) - cr.top}
      {@const mw = Math.abs(marquee.curClientX - marquee.startClientX)}
      {@const mh = Math.abs(marquee.curClientY - marquee.startClientY)}
      <div class="sb-marquee-box" style="left:{ml}px; top:{mt}px; width:{mw}px; height:{mh}px;"></div>
    {/if}
    {#if graph.scenes.length === 0 && groupsList.length === 0}
      <div class="sb-empty-card inner-fill">
        <strong class="sb-empty-title font-juno-serif">Visual Storyboard Canvas</strong>
        <p class="sb-empty-desc">
          Map scenes, characters, and Act/Chapter groups with centered reference images and curved connectors linked straight to your Word headings.
        </p>
        <button type="button" class="orange-pop-cta sb-primary-btn" onclick={() => addNode('scene')}>+ Create First Node</button>
      </div>
    {:else if filteredScenes.length === 0 && activeFilter !== 'all'}
      <div class="sb-empty-card inner-fill">
        <strong class="sb-empty-title font-juno-serif">No matching nodes</strong>
        <p class="sb-empty-desc">None of your {graph.scenes.length} storyboard nodes match this filter.</p>
        <button type="button" class="sb-tb-btn inner-fill" onclick={() => (activeFilter = 'all')}>Show All Nodes</button>
      </div>
    {/if}

    <!-- World Coordinate Stage -->
    <div
      class="sb-world"
      style="transform: translate({vp.x}px, {vp.y}px) scale({vp.zoom}); transform-origin: 0 0;"
    >
      <!-- Draggable & Resizable Act / Chapter Group Frames -->
      {#each groupsList as grp (grp.id)}
        {@const gr = getGroupRect(grp)}
        {@const enclosedCount = nodesInsideGroup(grp).length}
        <section
          class="sb-group-frame"
          class:is-dragging={draggingGroup?.groupId === grp.id}
          style="left: {gr.x}px; top: {gr.y}px; width: {gr.w}px; height: {gr.h}px; --grp-color: {grp.color};"
          aria-label="Act or Chapter group {grp.title}"
        >
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div class="sb-group-head" onpointerdown={(e) => startGroupDrag(e, grp)}>
            <span class="drag-grip" title="Drag group frame and enclosed nodes together">⋮⋮</span>
            <input
              type="text"
              class="sb-group-title"
              value={grp.title}
              aria-label="Group frame title"
              placeholder="Act I / Chapter 1…"
              onpointerdown={(e) => e.stopPropagation()}
              oninput={(e) => updateGroup(grp.id, { title: (e.currentTarget as HTMLInputElement).value })}
            />
            <span class="sb-group-cnt" title="Enclosed nodes moving with this group">{enclosedCount}</span>
            <div class="node-head-tools" onpointerdown={(e) => e.stopPropagation()}>
              <ColorPalettePicker
                value={grp.color || '#6366F1'}
                variant="swatch"
                title="Group frame color"
                allowClear={false}
                onChange={(hex) => updateGroup(grp.id, { color: hex })}
              />
              <button
                type="button"
                class="node-del-btn"
                title="Delete group frame (keeps nodes)"
                aria-label="Delete group frame"
                onclick={() => deleteGroup(grp.id)}
              >×</button>
            </div>
          </div>

          <button
            type="button"
            class="sb-group-resize"
            title="Drag corner to resize group frame"
            aria-label="Resize group frame"
            onpointerdown={(e) => startGroupResize(e, grp)}
          ></button>
        </section>
      {/each}

      <!-- SVG Curved Bezier Connectors Layer -->
      <svg class="sb-edges-svg" aria-label="Storyboard connections">
        <defs>
          <marker id="sb-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="currentColor" />
          </marker>
        </defs>

        {#each filteredEdges as edge (edge.id)}
          {@const geom = edgeGeometry(edge)}
          {#if geom}
            {@const isSel = selectedEdgeId === edge.id}
            {@const isEdgeDimmed = Boolean(isolatedNeighborSet && (!isolatedNeighborSet.has(edge.source_id) || !isolatedNeighborSet.has(edge.target_id)))}
            {@const strokeCol = edge.color || (isSel ? 'var(--brand)' : '#ef4444')}
            <g class="sb-edge-group" class:is-dimmed-edge={isEdgeDimmed} style="color: {strokeCol};">
              <!-- Wide transparent click/right-click target -->
              <!-- svelte-ignore a11y_click_events_have_key_events -->
              <!-- svelte-ignore a11y_no_static_element_interactions -->
              <path
                d={geom.path}
                fill="none"
                stroke="transparent"
                stroke-width="18"
                class="sb-edge-hit"
                onclick={(e) => handleEdgeClick(e, edge)}
                oncontextmenu={(e) => {
                  e.preventDefault();
                  handleEdgeClick(e, edge);
                }}
              />
              <!-- Corkboard string curve -->
              <path
                d={geom.path}
                fill="none"
                stroke={strokeCol}
                stroke-width={isSel ? 3.2 : 2.3}
                stroke-linecap="round"
                class="sb-edge-stroke sb-cork-string"
              />
              <!-- Corkboard pin anchor dots -->
              <circle cx={geom.x1} cy={geom.y1} r="4.5" fill={strokeCol} class="sb-pin-dot" />
              <circle cx={geom.x2} cy={geom.y2} r="4.5" fill={strokeCol} class="sb-pin-dot" />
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

        <!-- Active Live Connection Draft Wire (Port Drag) -->
        {#if connecting}
          <path
            d={stringPath(connecting.startX, connecting.startY, connecting.curX, connecting.curY)}
            fill="none"
            stroke="var(--brand)"
            stroke-width="2.4"
            stroke-dasharray="6 5"
            stroke-linecap="round"
          />
          <circle cx={connecting.startX} cy={connecting.startY} r="4.5" fill="var(--brand)" />
          <circle cx={connecting.curX} cy={connecting.curY} r="4.5" fill="var(--brand)" />
        {/if}

        <!-- Multi-Select -> 1-Target Live Corkboard String Preview Lines -->
        {#if stringLink}
          {#each stringLink.sourceIds as srcId (srcId)}
            {@const srcNode = graph.scenes.find((n) => n.id === srcId)}
            {#if srcNode}
              {@const sp = nodePinPoint(srcNode)}
              <path
                d={stringPath(sp.x, sp.y, stringLink.curX, stringLink.curY)}
                fill="none"
                stroke="#ef4444"
                stroke-width="2.4"
                stroke-dasharray="6 4"
                stroke-linecap="round"
              />
              <circle cx={sp.x} cy={sp.y} r="4.5" fill="#ef4444" class="sb-pin-dot" />
            {/if}
          {/each}
          <circle cx={stringLink.curX} cy={stringLink.curY} r="5.5" fill="#ef4444" class="sb-pin-dot" />
        {/if}
      </svg>

      <!-- Storyboard Node Cards -->
      {#each filteredScenes as node (node.id)}
        {@const pos = getNodePos(node)}
        {@const dragTx = pos.x - node.x}
        {@const dragTy = pos.y - node.y}
        {@const isNodeDragging = draggingNode?.nodeId === node.id || Boolean(draggingNode?.groupIds.includes(node.id)) || Boolean(draggingGroup?.memberIds.includes(node.id))}
        {@const typeMeta = NODE_TYPE_META[node.node_type] ?? NODE_TYPE_META.scene}
        {@const accent = node.color || typeMeta.color}
        {@const imgUrl = imageUrlForNode(node)}
        {@const isLinked = node.section_anchor.trim().length > 0}
        {@const matchedHeading = isLinked
          ? (headingOptions.find((h) => h.id === node.section_anchor) || headingOptions.find((h) => h.text.trim().toLowerCase() === node.section_anchor.trim().toLowerCase()))
          : undefined}
        {@const linkedLabel = matchedHeading?.text || node.section_anchor}
        {@const resolvedSelectVal = matchedHeading ? matchedHeading.id : node.section_anchor}
        {@const isDropTarget = connecting?.hoverTargetId === node.id || stringLink?.hoverTargetId === node.id}
        {@const isSelected = selectedNodeSet.has(node.id)}
        {@const isDimmed = Boolean(isolatedNeighborSet && !isolatedNeighborSet.has(node.id))}
        {@const isPulsed = pulsedNodeId === node.id}
        {@const charMentions = node.node_type === 'character' ? (characterMentionMap.get(node.id) ?? 0) : 0}
        {@const nodeRefs = backlinksByNode.get(node.id) ?? []}
        {@const refsOpen = Boolean(expandedRefsNodeIds[node.id])}
        {@const outgoingMentions = mentionGraph.mentionsByNode.get(node.id) ?? []}
        {@const isBrokenLink = isLinked && !matchedHeading}

        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
        <article
          class="sb-node-card type-{node.node_type}"
          class:is-selected={isSelected}
          class:is-dragging={isNodeDragging}
          class:is-connect-target={isDropTarget}
          class:is-dimmed={isDimmed}
          class:is-pulsed={isPulsed}
          data-sb-node-id={node.id}
          style="left: {node.x}px; top: {node.y}px; width: {NODE_W}px; --node-accent: {accent};{dragTx !== 0 || dragTy !== 0 ? ` transform: translate3d(${dragTx}px, ${dragTy}px, 0);` : ''}"
          onpointerdown={(e) => startNodeDrag(e, node)}
          onclick={(e) => handleNodeCardClick(e, node)}
          oncontextmenu={(e) => handleNodeContextMenu(e, node)}
          ondragover={(e) => {
            if (node.node_type !== 'note') {
              e.preventDefault();
              dragOverImageNodeId = node.id;
            }
          }}
          ondragleave={() => {
            if (dragOverImageNodeId === node.id) dragOverImageNodeId = null;
          }}
          ondrop={(e) => {
            if (node.node_type !== 'note') void handleImageDrop(e, node.id);
          }}
        >
          <!-- Top Accent Bar + Compact Type Strip -->
          <div class="node-accent-bar" style="background: {accent};"></div>
          <div class="node-type-strip">
            <select
              class="node-type-sel"
              value={node.node_type}
              aria-label="Node type"
              title="Node type (Scene, Character, Image, Note)"
              style="color: {accent};"
              onchange={(e) =>
                updateNode(node.id, {
                  node_type: (e.currentTarget as HTMLSelectElement).value as StoryboardNodeType
                })}
            >
              <option value="scene">Scene</option>
              <option value="character">Character</option>
              <option value="image">Image</option>
              <option value="note">Note</option>
            </select>
            <div class="node-strip-right">
              {#if nodeRefs.length > 0}
                <button
                  type="button"
                  class="node-refs-pill"
                  class:active={refsOpen}
                  title="Show {nodeRefs.length} live backlink{nodeRefs.length === 1 ? '' : 's'} &amp; cross-references"
                  onpointerdown={(e) => e.stopPropagation()}
                  onclick={(e) => {
                    e.stopPropagation();
                    toggleRefsDrawer(node.id);
                  }}
                >
                  🔗 {nodeRefs.length} {nodeRefs.length === 1 ? 'ref' : 'refs'}
                </button>
              {/if}
              {#if node.node_type === 'character'}
                <button
                  type="button"
                  class="char-mention-btn"
                  disabled={charMentions === 0 || !onCycleMention}
                  title={charMentions > 0
                    ? `Click to cycle through ${charMentions} mention${charMentions === 1 ? '' : 's'} of "${node.title}" in Word`
                    : 'Mentions of this character name in your active Word document'}
                  onclick={() => onCycleMention?.(node.title.trim())}
                >
                  {charMentions} {charMentions === 1 ? 'hit' : 'hits'}
                </button>
              {/if}
              {#if node.node_type === 'scene'}
                <button
                  type="button"
                  class="node-cmt-btn"
                  title={isLinked
                    ? `Send to Word Comment linked to "${linkedLabel}"`
                    : 'Send this node as a margin comment in Juno Word'}
                  onclick={() => onSendToComment(node)}
                >
                  💬
                </button>
              {/if}
              <!-- svelte-ignore a11y_no_static_element_interactions -->
              <div class="node-head-tools" onpointerdown={(e) => e.stopPropagation()}>
                <ColorPalettePicker
                  value={node.color || accent}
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
          </div>

          <!-- Input Port (Left) -->
          <button
            type="button"
            class="node-port port-in"
            class:port-hot={isDropTarget}
            title="Drop string here to link into this node"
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

          {#if node.node_type === 'character'}
            <!-- CHARACTER CARD: 3 DISTINCT SECTIONS -->
            <!-- Section 1: Name (+ optional small avatar) -->
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="node-header char-sec-name" onpointerdown={(e) => startNodeDrag(e, node)}>
              <span class="drag-grip" title="Drag card">⋮⋮</span>
              <button
                type="button"
                class="char-avatar-btn"
                title={imgUrl ? 'Change character avatar (Disk)' : 'Add optional small avatar'}
                onclick={(e) => {
                  e.stopPropagation();
                  triggerDiskImagePicker(node.id);
                }}
              >
                {#if imgUrl}
                  <img src={imgUrl} alt={node.title} class="char-avatar-img" />
                {:else}
                  <span>👤</span>
                {/if}
              </button>
              <input
                type="text"
                class="node-title-inp char-name-inp"
                value={node.title}
                placeholder="Character name…"
                aria-label="Character name"
                onpointerdown={(e) => e.stopPropagation()}
                oninput={(e) => updateNode(node.id, { title: (e.currentTarget as HTMLInputElement).value })}
              />
            </div>

            <!-- Section 2: Attributes & Traits (list style) -->
            <div class="char-sec-block hairline-t">
              <div class="char-sec-label">Attributes &amp; Traits</div>
              {#if (node.traits ?? []).length > 0}
                <ul class="char-trait-list">
                  {#each node.traits as tr, tIdx (tIdx)}
                    <li class="char-trait-row">
                      <span class="char-trait-dot" style="background:{accent};"></span>
                      <input
                        type="text"
                        class="char-trait-inp"
                        value={tr}
                        aria-label="Character trait {tIdx + 1}"
                        oninput={(e) => updateTraitInNode(node, tIdx, (e.currentTarget as HTMLInputElement).value)}
                      />
                      <button
                        type="button"
                        class="char-trait-rm"
                        title="Remove trait"
                        aria-label="Remove trait"
                        onclick={() => removeTraitFromNode(node, tIdx)}
                      >×</button>
                    </li>
                  {/each}
                </ul>
              {/if}
              <div class="char-trait-add">
                <input
                  type="text"
                  class="char-inp"
                  placeholder="Add trait or attribute…"
                  aria-label="New character trait"
                  value={traitDraftByNode[node.id] || ''}
                  oninput={(e) => {
                    traitDraftByNode = { ...traitDraftByNode, [node.id]: (e.currentTarget as HTMLInputElement).value };
                  }}
                  onkeydown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      addTraitToNode(node);
                    }
                  }}
                />
                <button type="button" class="char-add-btn" title="Add trait" onclick={() => addTraitToNode(node)}>+</button>
              </div>
            </div>

            <!-- Section 3: Empty Multi-Textbox -->
            <div class="char-sec-block hairline-t">
              <div class="char-sec-head-row">
                <span class="char-sec-label">Notes</span>
                <button type="button" class="char-addbox-btn" onclick={() => addTextBoxToNode(node)}>+ Add box</button>
              </div>
              <textarea
                class="node-desc char-multi-ta"
                rows="2"
                placeholder="Backstory, motivation, voice… (type @ to cross-link)"
                aria-label="Character notes"
                value={node.summary}
                oninput={(e) => handleMentionTextareaInput(e, node, null)}
                onkeydown={handleMentionTextareaKeydown}
              ></textarea>
              {#each node.text_blocks ?? [] as blk, bIdx (bIdx)}
                <div class="char-extra-box">
                  <textarea
                    class="node-desc char-multi-ta"
                    rows="2"
                    placeholder="Additional notes… (type @ to cross-link)"
                    aria-label="Additional character textbox {bIdx + 1}"
                    value={blk}
                    oninput={(e) => handleMentionTextareaInput(e, node, bIdx)}
                    onkeydown={handleMentionTextareaKeydown}
                  ></textarea>
                  <button
                    type="button"
                    class="char-box-rm"
                    title="Remove textbox"
                    aria-label="Remove textbox"
                    onclick={() => removeTextBoxFromNode(node, bIdx)}
                  >×</button>
                </div>
              {/each}
            </div>

          {:else if node.node_type === 'image'}
            <!-- IMAGE-FIRST CARD -->
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="img-card-drag-bar" onpointerdown={(e) => startNodeDrag(e, node)} title="Drag image card">
              <span class="drag-grip">⋮⋮</span>
            </div>
            <div
              class="node-img-frame is-image-card"
              class:has-img={Boolean(imgUrl)}
              class:drag-over={dragOverImageNodeId === node.id}
            >
              {#if uploadingNodeId === node.id}
                <div class="img-uploading">Uploading image…</div>
              {:else if imgUrl}
                <img
                  src={imgUrl}
                  alt={node.title || 'Storyboard image'}
                  class="node-img"
                  style="object-fit: {node.image_fit}; object-position: center;"
                  draggable="false"
                />
                <div class="img-overlay-tools">
                  <button
                    type="button"
                    class="img-pill"
                    onclick={() => updateNode(node.id, { image_fit: node.image_fit === 'cover' ? 'contain' : 'cover' })}
                  >{node.image_fit === 'cover' ? 'Contain' : 'Cover'}</button>
                  <button type="button" class="img-pill" onclick={() => triggerDiskImagePicker(node.id)}>Disk</button>
                  <button type="button" class="img-pill" onclick={() => openGalleryForNode(node.id)}>Gallery</button>
                  <button
                    type="button"
                    class="img-pill img-rm"
                    aria-label="Remove image"
                    onclick={() => updateNode(node.id, { image_filename: '', image_src_kind: '' })}
                  >×</button>
                </div>
              {:else}
                <div class="img-empty">
                  <button type="button" class="img-pick-main" onclick={() => triggerDiskImagePicker(node.id)}>
                    <span class="img-drop-ic">🖼</span>
                    <span>Drop image or Disk</span>
                  </button>
                  <button type="button" class="img-gal-btn" onclick={() => openGalleryForNode(node.id)}>
                    Juno Gallery
                  </button>
                </div>
              {/if}
            </div>
            <div class="img-caption-row">
              <input
                type="text"
                class="img-caption-inp"
                value={node.title}
                placeholder="Caption…"
                aria-label="Image caption"
                oninput={(e) => updateNode(node.id, { title: (e.currentTarget as HTMLInputElement).value })}
              />
            </div>

          {:else if node.node_type === 'note'}
            <!-- COMPACT STICKY-NOTE CARD (no image box, no Word-link footer) -->
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="node-header" onpointerdown={(e) => startNodeDrag(e, node)}>
              <span class="drag-grip" title="Drag sticky note">⋮⋮</span>
              <input
                type="text"
                class="node-title-inp"
                value={node.title}
                placeholder="Note title…"
                aria-label="Note title"
                onpointerdown={(e) => e.stopPropagation()}
                oninput={(e) => updateNode(node.id, { title: (e.currentTarget as HTMLInputElement).value })}
              />
            </div>
            <div class="node-body note-body">
              <textarea
                class="node-desc note-ta"
                rows="4"
                placeholder="Jot down a quick idea, reminder, or clue… (type @ to mention)"
                aria-label="Sticky note text"
                value={node.summary}
                oninput={(e) => handleMentionTextareaInput(e, node, null)}
                onkeydown={handleMentionTextareaKeydown}
              ></textarea>
            </div>

          {:else}
            <!-- SCENE CARD: Title, optional compact image dropzone, scene notes, Word section link -->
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
                placeholder="Scene title…"
                aria-label="Scene title"
                onpointerdown={(e) => e.stopPropagation()}
                oninput={(e) => updateNode(node.id, { title: (e.currentTarget as HTMLInputElement).value })}
              />
            </div>

            <div
              class="node-img-frame is-scene-compact"
              class:has-img={Boolean(imgUrl)}
              class:drag-over={dragOverImageNodeId === node.id}
            >
              {#if uploadingNodeId === node.id}
                <div class="img-uploading">Uploading image…</div>
              {:else if imgUrl}
                <img
                  src={imgUrl}
                  alt={node.title || 'Scene reference'}
                  class="node-img"
                  style="object-fit: {node.image_fit}; object-position: center;"
                  draggable="false"
                />
                <div class="img-overlay-tools">
                  <button
                    type="button"
                    class="img-pill"
                    onclick={() => updateNode(node.id, { image_fit: node.image_fit === 'cover' ? 'contain' : 'cover' })}
                  >{node.image_fit === 'cover' ? 'Contain' : 'Cover'}</button>
                  <button type="button" class="img-pill" onclick={() => triggerDiskImagePicker(node.id)}>Disk</button>
                  <button type="button" class="img-pill" onclick={() => openGalleryForNode(node.id)}>Gallery</button>
                  <button
                    type="button"
                    class="img-pill img-rm"
                    aria-label="Remove image"
                    onclick={() => updateNode(node.id, { image_filename: '', image_src_kind: '' })}
                  >×</button>
                </div>
              {:else}
                <div class="img-empty is-compact-row">
                  <button type="button" class="img-pick-compact" onclick={() => triggerDiskImagePicker(node.id)}>
                    🖼 Drop / Disk
                  </button>
                  <button type="button" class="img-gal-btn" onclick={() => openGalleryForNode(node.id)}>
                    Juno Gallery
                  </button>
                </div>
              {/if}
            </div>

            <div class="node-body">
              <textarea
                class="node-desc"
                rows="3"
                placeholder="Write scene notes, beats, or cause & effect… (type @ to mention)"
                aria-label="Scene notes"
                value={node.summary}
                oninput={(e) => handleMentionTextareaInput(e, node, null)}
                onkeydown={handleMentionTextareaKeydown}
              ></textarea>
            </div>

            {#if isBrokenLink}
              <!-- svelte-ignore a11y_no_static_element_interactions -->
              <div class="broken-link-bar" onpointerdown={(e) => e.stopPropagation()}>
                <span class="broken-chip" title="Saved heading '{node.section_anchor}' no longer exists in the Word document">⚠ Missing heading</span>
                <button type="button" class="broken-act" onclick={() => relinkMissingHeading(node)}>Re-link</button>
                <button type="button" class="broken-act" onclick={() => updateNode(node.id, { section_anchor: '' })}>Unlink</button>
              </div>
            {/if}

            <div class="node-footer hairline-t">
              <select
                class="node-anchor-sel"
                value={resolvedSelectVal}
                aria-label="Link to Word document heading"
                title={headingOptions.length === 0 ? 'Add H1/H2/H3 headings in your Word document to link sections' : 'Link this scene to a Word section heading'}
                onchange={(e) => updateNode(node.id, { section_anchor: (e.currentTarget as HTMLSelectElement).value })}
              >
                <option value="">— Link Word section —</option>
                {#if !matchedHeading && isLinked}
                  <option value={node.section_anchor}>⚠ Missing · {node.section_anchor}</option>
                {/if}
                {#each headingOptions as h, hIdx (h.id)}
                  <option value={h.id}>{'  '.repeat(Math.max(0, h.level - 1))}H{h.level} #{hIdx + 1} · {h.text}</option>
                {/each}
              </select>

              <button
                type="button"
                class="node-goto-btn"
                disabled={!isLinked || isBrokenLink}
                title={isBrokenLink ? 'Heading missing — re-link first' : isLinked ? `Jump to "${matchedHeading?.text || node.section_anchor}" in Word` : 'Select a Word heading first'}
                onclick={() => {
                  if (isLinked && !isBrokenLink) onJumpAnchor(matchedHeading?.id || node.section_anchor);
                }}
              >
                Go →
              </button>
            </div>
          {/if}

          <!-- Inline @Mention Cross-Ref Chips -->
          {#if outgoingMentions.length > 0}
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="node-mention-chips hairline-t" onpointerdown={(e) => e.stopPropagation()}>
              {#each outgoingMentions as mNode (mNode.id)}
                <button
                  type="button"
                  class="mention-chip"
                  style="--mc-col: {mNode.color || (NODE_TYPE_META[mNode.node_type]?.color ?? '#2E75B6')};"
                  title="Jump to {NODE_TYPE_META[mNode.node_type]?.label}: {mNode.title}"
                  onclick={(e) => {
                    e.stopPropagation();
                    centerOnNode(mNode.id);
                  }}
                >
                  @{mNode.title}
                </button>
              {/each}
            </div>
          {/if}

          <!-- Collapsible Live Backlinks Drawer -->
          {#if refsOpen && nodeRefs.length > 0}
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="node-refs-drawer hairline-t" onpointerdown={(e) => e.stopPropagation()}>
              {#each nodeRefs as r (r.id)}
                <button
                  type="button"
                  class="ref-row"
                  onclick={(e) => {
                    e.stopPropagation();
                    jumpToBacklink(r);
                  }}
                >
                  <span class="ref-badge">{r.badge}</span>
                  <span class="ref-lbl">{r.label}</span>
                  <span class="ref-go">↗</span>
                </button>
              {/each}
            </div>
          {/if}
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

    <!-- Bottom-Right Canvas Mini-Map -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="sb-minimap" class:collapsed={!showMinimap} onpointerdown={(e) => e.stopPropagation()}>
      <div class="sb-mm-head">
        <span class="sb-mm-title">Map</span>
        <button
          type="button"
          class="sb-mm-toggle"
          title={showMinimap ? 'Collapse mini-map' : 'Expand mini-map'}
          aria-label={showMinimap ? 'Collapse mini-map' : 'Expand mini-map'}
          onclick={() => (showMinimap = !showMinimap)}
        >
          {showMinimap ? '▾' : '▴'}
        </button>
      </div>
      {#if showMinimap}
        <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
        <svg
          class="sb-mm-svg"
          width={minimapData.W}
          height={minimapData.H}
          viewBox="0 0 {minimapData.W} {minimapData.H}"
          role="img"
          aria-label="Storyboard canvas mini-map — click to pan"
          onpointerdown={handleMinimapPointerDown}
        >
          {#each groupsList as g (g.id)}
            {@const gr = getGroupRect(g)}
            {@const p = minimapData.toMini(gr.x, gr.y)}
            <rect
              x={p.x}
              y={p.y}
              width={Math.max(4, gr.w * minimapData.scale)}
              height={Math.max(4, gr.h * minimapData.scale)}
              rx="2"
              fill={g.color}
              fill-opacity="0.16"
              stroke={g.color}
              stroke-opacity="0.65"
              stroke-width="1"
            />
          {/each}
          {#each filteredEdges as e (e.id)}
            {@const src = graph.scenes.find((n) => n.id === e.source_id)}
            {@const dst = graph.scenes.find((n) => n.id === e.target_id)}
            {#if src && dst}
              {@const sp = getNodePos(src)}
              {@const dp = getNodePos(dst)}
              {@const m1 = minimapData.toMini(sp.x + NODE_W / 2, sp.y + 80)}
              {@const m2 = minimapData.toMini(dp.x + NODE_W / 2, dp.y + 80)}
              <line x1={m1.x} y1={m1.y} x2={m2.x} y2={m2.y} stroke="var(--accent)" stroke-opacity="0.55" stroke-width="1" />
            {/if}
          {/each}
          {#each filteredScenes as n (n.id)}
            {@const np = getNodePos(n)}
            {@const mp = minimapData.toMini(np.x, np.y)}
            {@const col = n.color || (NODE_TYPE_META[n.node_type]?.color ?? '#2E75B6')}
            <rect
              x={mp.x}
              y={mp.y}
              width={Math.max(6, NODE_W * minimapData.scale)}
              height={Math.max(5, 220 * minimapData.scale)}
              rx="1.5"
              fill={col}
              fill-opacity="0.88"
            />
          {/each}
          <rect
            x={minimapData.vpRect.x}
            y={minimapData.vpRect.y}
            width={minimapData.vpRect.w}
            height={minimapData.vpRect.h}
            rx="2"
            fill="none"
            stroke="var(--brand)"
            stroke-width="1.4"
          />
        </svg>
      {/if}
    </div>
  </div>
  {/if}

  {#if isolatedNodeId}
    {@const isoNode = graph.scenes.find((n) => n.id === isolatedNodeId)}
    <div class="sb-isolate-banner aerogel-rain">
      <span>🎯 Isolated: <strong>{isoNode?.title || 'Node'}</strong> ({(isolatedNeighborSet?.size ?? 1) - 1} connected)</span>
      <button type="button" class="sb-iso-clear" onclick={() => (isolatedNodeId = null)}>Show All (Esc)</button>
    </div>
  {/if}
</section>

<!-- Portaled @Mention Autocomplete Picker -->
{#if mentionMenu && mentionCandidates.length > 0}
  <div use:portal class="sb-mention-portal">
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
      class="sb-mention-menu aerogel-rain"
      style="left: {mentionMenu.x}px; top: {mentionMenu.y}px;"
      onmousedown={(e) => e.preventDefault()}
    >
      <div class="sb-mm-head">Mention node (↑↓ Enter)</div>
      {#each mentionCandidates as cand, idx (cand.id)}
        {@const tm = NODE_TYPE_META[cand.node_type] ?? NODE_TYPE_META.scene}
        <button
          type="button"
          class="sb-mm-item"
          class:active={idx === mentionMenu.activeIdx}
          onclick={() => applyMentionSelection(cand)}
        >
          <span class="sb-mm-dot" style="background: {cand.color || tm.color};"></span>
          <span class="sb-mm-title">{cand.title}</span>
          <span class="sb-mm-type">{tm.label}</span>
        </button>
      {/each}
    </div>
  </div>
{/if}

<ContextMenu
  open={ctxMenu.open}
  x={ctxMenu.x}
  y={ctxMenu.y}
  items={ctxMenu.items}
  onClose={() => (ctxMenu = { ...ctxMenu, open: false })}
/>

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
    flex-wrap: wrap;
  }

  .sb-primary-btn {
    padding: 5px 12px;
    font-size: 11.5px;
    border-radius: 9px;
    white-space: nowrap;
    flex-shrink: 0;
  }

  .sb-tb-btn {
    padding: 5px 10px;
    font-size: 11.5px;
    border-radius: 9px;
    color: var(--ink);
    white-space: nowrap;
    flex-shrink: 0;
  }

  .sb-tb-btn:hover {
    border-color: var(--accent);
  }

  .sb-seg {
    display: inline-flex;
    align-items: center;
    padding: 2px;
    border-radius: 9px;
    gap: 2px;
  }

  .sb-seg-btn {
    padding: 3px 9px;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
    transition: background 0.12s ease, color 0.12s ease;
  }

  .sb-seg-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
  }

  .sb-flt-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 8px;
    border-radius: 8px;
    font-size: 11px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.34);
    border: 1px solid rgba(var(--accent-rgb), 0.16);
    white-space: nowrap;
    flex-shrink: 0;
    transition: border-color 0.12s ease, color 0.12s ease, background 0.12s ease;
  }

  .sb-flt-btn:hover {
    color: var(--ink);
    border-color: var(--accent);
  }

  .sb-flt-btn.active {
    color: var(--brand-ink);
    background: var(--brand);
    border-color: var(--brand);
  }

  .sb-flt-cnt {
    font-size: 10px;
    opacity: 0.8;
    font-variant-numeric: tabular-nums;
  }

  .sb-exp-group {
    display: inline-flex;
    align-items: center;
    gap: 4px;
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
    touch-action: none;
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
    user-select: none;
    touch-action: none;
    cursor: grab;
    transition: box-shadow 0.14s ease, border-color 0.14s ease;
  }

  .sb-node-card.is-dragging {
    z-index: 20;
    cursor: grabbing;
    will-change: transform;
    transition: none;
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
    color: var(--danger);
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
    flex-shrink: 0;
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
    color: var(--danger);
    background: rgba(239, 68, 68, 0.12);
    border: 1px solid rgba(239, 68, 68, 0.25);
  }

  .ep-del:hover {
    background: #ef4444;
    color: #fff;
  }

  /* Draggable & Resizable Act / Chapter Group Frames */
  .sb-group-frame {
    position: absolute;
    z-index: 1;
    border-radius: 16px;
    border: 1.5px dashed color-mix(in srgb, var(--grp-color, var(--accent)) 62%, transparent);
    background: color-mix(in srgb, var(--grp-color, var(--accent)) 8%, transparent);
    box-sizing: border-box;
    pointer-events: none;
  }

  .sb-group-frame.is-dragging {
    border-style: solid;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.22);
  }

  .sb-group-head {
    pointer-events: auto;
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 7px 10px;
    border-radius: 15px 15px 0 0;
    background: color-mix(in srgb, var(--grp-color, var(--accent)) 18%, rgba(var(--panel-rgb), 0.85));
    border-bottom: 1px solid color-mix(in srgb, var(--grp-color, var(--accent)) 32%, transparent);
    cursor: grab;
  }

  .sb-group-head:active {
    cursor: grabbing;
  }

  .sb-group-title {
    flex: 1;
    min-width: 0;
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.03em;
    outline: none;
  }

  .sb-group-cnt {
    font-size: 10px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    background: rgba(var(--panel-rgb), 0.8);
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }

  .sb-group-resize {
    pointer-events: auto;
    position: absolute;
    right: 4px;
    bottom: 4px;
    width: 16px;
    height: 16px;
    cursor: nwse-resize;
    border-radius: 4px;
    background: linear-gradient(
      135deg,
      transparent 45%,
      color-mix(in srgb, var(--grp-color, var(--accent)) 75%, transparent) 45%,
      color-mix(in srgb, var(--grp-color, var(--accent)) 75%, transparent) 58%,
      transparent 58%,
      transparent 72%,
      color-mix(in srgb, var(--grp-color, var(--accent)) 75%, transparent) 72%
    );
  }

  /* Character Profile & Live Mention Counter */
  .node-strip-right {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }

  .char-mention-btn {
    font-size: 10px;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 999px;
    background: rgba(16, 185, 129, 0.16);
    color: #10b981;
    border: 1px solid rgba(16, 185, 129, 0.35);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .char-mention-btn:hover:not(:disabled) {
    background: #10b981;
    color: #fff;
  }

  .char-mention-btn:disabled {
    opacity: 0.45;
    cursor: default;
    color: var(--muted);
    border-color: rgba(var(--accent-rgb), 0.2);
    background: rgba(var(--bg-rgb), 0.35);
  }

  .char-profile-box {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .node-char-pad {
    padding: 0 10px 4px;
  }

  .char-row-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px;
  }

  .char-mention-row {
    display: flex;
    align-items: center;
    gap: 5px;
  }

  .char-inp {
    width: 100%;
    min-width: 0;
    background: rgba(var(--bg-rgb), 0.38);
    border: 1px solid rgba(var(--accent-rgb), 0.18);
    border-radius: 6px;
    padding: 3px 6px;
    color: var(--ink);
    font-size: 10.5px;
    outline: none;
  }

  .char-inp:focus {
    border-color: var(--node-accent, var(--accent));
  }

  /* Bottom-Right Mini-Map */
  .sb-minimap {
    position: absolute;
    right: 14px;
    bottom: 14px;
    z-index: 30;
    border-radius: 12px;
    background: rgba(var(--panel-rgb), 0.92);
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.26);
    backdrop-filter: blur(8px);
    overflow: hidden;
    user-select: none;
  }

  .sb-minimap.collapsed {
    width: 78px;
  }

  .sb-mm-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 8px;
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.14);
  }

  .sb-mm-title {
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
  }

  .sb-mm-toggle {
    font-size: 11px;
    color: var(--muted);
    padding: 0 3px;
  }

  .sb-mm-svg {
    display: block;
    cursor: crosshair;
    background: rgba(var(--bg-rgb), 0.45);
  }

  /* Sequenced Horizontal Timeline View */
  .sb-timeline-wrap {
    position: relative;
    flex: 1;
    min-height: 0;
    overflow-x: auto;
    overflow-y: auto;
    padding: 28px 24px;
    background: rgba(var(--bg-rgb), 0.48);
  }

  .sb-tl-track {
    position: relative;
    display: flex;
    align-items: flex-start;
    gap: 18px;
    min-width: max-content;
    padding-top: 28px;
  }

  .sb-tl-rail {
    position: absolute;
    left: 20px;
    right: 20px;
    top: 13px;
    height: 2px;
    background: linear-gradient(90deg, rgba(var(--accent-rgb), 0.2), var(--brand), rgba(var(--accent-rgb), 0.2));
  }

  .sb-tl-card {
    position: relative;
    width: 274px;
    flex-shrink: 0;
    border-radius: 14px;
    padding: 12px;
    background: rgba(var(--panel-rgb), 0.96);
    border: 1px solid rgba(var(--accent-rgb), 0.24);
    border-top: 4px solid var(--node-accent, var(--accent));
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.18);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .sb-tl-dot {
    position: absolute;
    top: -31px;
    left: 16px;
    width: 24px;
    height: 24px;
    border-radius: 999px;
    color: #fff;
    font-size: 10px;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 0 3px rgba(var(--panel-rgb), 0.95);
    font-variant-numeric: tabular-nums;
  }

  .sb-tl-card-top {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .sb-tl-type {
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }

  .sb-tl-group {
    font-size: 9.5px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    border: 1px solid;
    max-width: 110px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .sb-tl-order {
    margin-left: auto;
    display: inline-flex;
    gap: 3px;
  }

  .sb-tl-mv {
    width: 22px;
    height: 20px;
    border-radius: 6px;
    font-size: 11px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.42);
    border: 1px solid rgba(var(--accent-rgb), 0.18);
  }

  .sb-tl-mv:disabled {
    opacity: 0.35;
    cursor: not-allowed;
  }

  .sb-tl-title {
    font-size: 13.5px;
    border-bottom: 1px solid rgba(var(--accent-rgb), 0.14);
    padding-bottom: 4px;
  }

  .sb-tl-thumb {
    height: 110px;
    border-radius: 8px;
    overflow: hidden;
    background: rgba(var(--bg-rgb), 0.5);
  }

  .sb-tl-thumb img {
    width: 100%;
    height: 100%;
    display: block;
  }

  .sb-tl-desc {
    min-height: 58px;
  }

  .sb-tl-tension {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .sb-tl-t-lbl {
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .sb-tl-t-slider {
    flex: 1;
    accent-color: var(--node-accent, var(--brand));
    cursor: pointer;
  }

  .sb-tl-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 4px;
    border-top: 1px solid rgba(var(--accent-rgb), 0.14);
  }

  .sb-node-card.is-selected {
    box-shadow: 0 0 0 2.5px var(--brand, #f97316), 0 12px 28px rgba(0, 0, 0, 0.28);
  }
  .sb-node-card.type-note {
    background: color-mix(in srgb, var(--node-accent, #f59e0b) 12%, var(--panel, #1e293b));
  }
  .sb-canvas.is-string-linking {
    cursor: crosshair;
  }
  .sb-link-pill.active {
    background: var(--brand, #f97316);
    color: var(--brand-ink, #ffffff);
  }
  .sb-string-banner {
    position: absolute;
    top: 12px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 45;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink);
    border: 1px solid rgba(239, 68, 68, 0.45);
  }
  .sb-marquee-box {
    position: absolute;
    z-index: 42;
    pointer-events: none;
    border: 1.5px dashed var(--brand, #f97316);
    background: rgba(var(--accent-rgb, 249, 115, 22), 0.14);
    border-radius: 6px;
  }
  .sb-cork-string {
    filter: drop-shadow(0 2px 3px rgba(0, 0, 0, 0.25));
  }
  .sb-pin-dot {
    stroke: #ffffff;
    stroke-width: 1.5;
  }
  .char-sec-name {
    gap: 8px;
  }
  .char-avatar-btn {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    border: 1px solid var(--line);
    background: rgba(var(--bg-rgb), 0.35);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    padding: 0;
    flex-shrink: 0;
    cursor: pointer;
    font-size: 14px;
  }
  .char-avatar-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .char-name-inp {
    font-size: 14px;
    font-weight: 700;
  }
  .char-sec-block {
    padding: 8px 10px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .char-sec-head-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .char-sec-label {
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
  }
  .char-trait-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .char-trait-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .char-trait-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .char-trait-inp {
    flex: 1;
    min-width: 0;
    background: rgba(var(--bg-rgb), 0.24);
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 3px 6px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .char-trait-inp:focus {
    border-color: var(--node-accent, var(--brand));
    outline: none;
  }
  .char-trait-rm,
  .char-box-rm {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    border: none;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    font-size: 13px;
    line-height: 1;
    flex-shrink: 0;
  }
  .char-trait-rm:hover,
  .char-box-rm:hover {
    color: var(--danger);
  }
  .char-trait-add {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .char-add-btn,
  .char-addbox-btn {
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid var(--line);
    background: rgba(var(--bg-rgb), 0.35);
    color: var(--ink);
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    flex-shrink: 0;
  }
  .char-multi-ta {
    min-height: 46px;
  }
  .char-extra-box {
    display: flex;
    align-items: flex-start;
    gap: 4px;
  }
  .char-extra-box .char-multi-ta {
    flex: 1;
  }
  .img-card-drag-bar {
    padding: 2px 10px;
    cursor: grab;
    display: flex;
    align-items: center;
    color: var(--muted);
  }
  .node-img-frame.is-image-card {
    min-height: 168px;
    margin: 0 8px 6px;
  }
  .node-img-frame.is-scene-compact:not(.has-img) {
    height: auto;
    min-height: 36px;
    padding: 5px 8px;
  }
  .img-empty.is-compact-row {
    flex-direction: row;
    justify-content: space-between;
    padding: 0;
    gap: 6px;
  }
  .img-pick-compact {
    background: transparent;
    border: none;
    color: var(--muted);
    font-size: 11px;
    cursor: pointer;
    padding: 2px 4px;
  }
  .img-pick-compact:hover {
    color: var(--ink);
  }
  .img-caption-row {
    padding: 2px 10px 8px;
  }
  .img-caption-inp {
    width: 100%;
    background: transparent;
    border: none;
    font-size: 11.5px;
    color: var(--muted);
    text-align: center;
    outline: none;
  }
  .img-caption-inp:focus {
    color: var(--ink);
  }
  .note-body {
    padding-top: 2px;
    padding-bottom: 10px;
  }
  .note-ta {
    min-height: 82px;
  }

  /* Phase 9: Cross-Referencing, Backlinks, Broken Links, @Mentions & Isolate Connected */
  .sb-node-card.is-dimmed {
    opacity: 0.16;
    filter: grayscale(0.45);
    transition: opacity 0.16s ease, filter 0.16s ease;
  }
  .sb-node-card.is-pulsed {
    box-shadow: 0 0 0 3px var(--brand), 0 0 26px rgba(var(--brand-rgb), 0.55);
  }
  .sb-edge-group.is-dimmed-edge {
    opacity: 0.12;
  }
  .node-refs-pill {
    padding: 1px 7px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.16);
    border: 1px solid rgba(var(--accent-rgb), 0.3);
    cursor: pointer;
    white-space: nowrap;
  }
  .node-refs-pill.active,
  .node-refs-pill:hover {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--brand);
  }
  .node-mention-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    padding: 5px 10px;
    background: rgba(var(--bg-rgb), 0.14);
  }
  .mention-chip {
    padding: 1px 7px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 600;
    color: var(--ink);
    background: color-mix(in srgb, var(--mc-col, #2e75b6) 22%, transparent);
    border: 1px solid color-mix(in srgb, var(--mc-col, #2e75b6) 55%, transparent);
    cursor: pointer;
  }
  .mention-chip:hover {
    filter: brightness(1.12);
  }
  .node-refs-drawer {
    padding: 6px 8px;
    display: flex;
    flex-direction: column;
    gap: 3px;
    background: rgba(var(--bg-rgb), 0.24);
    max-height: 152px;
    overflow-y: auto;
  }
  .ref-row {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 3px 6px;
    border-radius: 6px;
    font-size: 10.5px;
    color: var(--ink);
    text-align: left;
    background: rgba(var(--panel-rgb), 0.45);
    cursor: pointer;
  }
  .ref-row:hover {
    background: rgba(var(--accent-rgb), 0.22);
  }
  .ref-badge {
    font-size: 9.5px;
    font-weight: 700;
    color: var(--accent);
    white-space: nowrap;
  }
  .ref-lbl {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .ref-go {
    color: var(--muted);
    font-size: 10px;
  }
  .broken-link-bar {
    display: flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    background: rgba(245, 158, 11, 0.16);
    border-top: 1px solid rgba(245, 158, 11, 0.35);
    font-size: 10.5px;
  }
  .broken-chip {
    color: var(--warn);
    font-weight: 700;
    margin-right: auto;
  }
  .broken-act {
    padding: 1px 6px;
    border-radius: 5px;
    font-size: 10px;
    font-weight: 600;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.38);
    border: 1px solid rgba(245, 158, 11, 0.4);
    cursor: pointer;
  }
  .broken-act:hover {
    background: rgba(245, 158, 11, 0.28);
  }
  .sb-isolate-banner {
    position: absolute;
    top: 56px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 45;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--ink);
    border: 1px solid rgba(var(--brand-rgb), 0.45);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.35);
  }
  .sb-iso-clear {
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    background: var(--brand);
    color: var(--brand-ink);
    cursor: pointer;
  }
  .sb-mention-portal {
    position: fixed;
    inset: 0;
    z-index: 9700;
    pointer-events: none;
  }
  .sb-mention-menu {
    position: fixed;
    pointer-events: auto;
    width: 244px;
    padding: 6px;
    border-radius: 11px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.97));
    border: 1px solid rgba(var(--accent-rgb), 0.36);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .sb-mm-head {
    font-size: 9.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    padding: 2px 6px 4px;
  }
  .sb-mm-item {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 5px 7px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
    text-align: left;
    cursor: pointer;
  }
  .sb-mm-item:hover,
  .sb-mm-item.active {
    background: rgba(var(--brand-rgb), 0.24);
  }
  .sb-mm-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .sb-mm-title {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 600;
  }
  .sb-mm-type {
    font-size: 10px;
    color: var(--muted);
  }

  @media (max-width: 1120px) {
    .sb-tb-center {
      order: 3;
      width: 100%;
      flex-wrap: wrap;
    }
  }
</style>

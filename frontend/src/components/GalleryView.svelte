<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import { engineScheduler } from '../lib/engineScheduler';
  import {
    GALLERY_CLOSET_ROOM,
    createGalleryRoom,
    deleteGalleryArtwork,
    deleteGalleryRoom,
    getGallery,
    renameGalleryRoom,
    resetGallerySettings,
    updateGalleryArtwork,
    updateGallerySettings,
    uploadGalleryArtwork,
    type GalleryAtmosphere,
    type GalleryItem,
    type GalleryMarbleStyle,
    type GalleryRoom,
    type GalleryRoomInfo,
    type GallerySettings,
    type GallerySpatialMode
  } from '../lib/bridge';
  import {
    GalleryEngine,
    type GalleryDisplayArtwork,
    type GalleryHudSnapshot
  } from '../lib/gallery/GalleryEngine';
  import { THEMES, type ThemeKey } from '../lib/themes';
  import GalleryCloset from './gallery/GalleryCloset.svelte';
  import GalleryEditModal from './gallery/GalleryEditModal.svelte';
  import GalleryPlacard from './gallery/GalleryPlacard.svelte';
  import GallerySubSettings from './gallery/GallerySubSettings.svelte';

  interface Props {
    themeKey: ThemeKey;
    onZenChange: (zen: boolean) => void;
    onNotify: (msg: string) => void;
  }

  let { themeKey, onZenChange, onNotify }: Props = $props();

  type GalleryTab = '3d' | 'closet';

  const QUICK_MODES: GallerySpatialMode[] = ['MASP', 'LOUVRE', 'ORANGERIE', 'BARNES', 'ORBIT', 'SOLID'];

  const MODE_HINTS: Record<GallerySpatialMode, string> = {
    ORBIT: 'DRAG OR SCROLL TO ORBIT · CLICK ARTWORK TO INSPECT · DROP IMAGE TO HANG',
    PINCH: 'SCROLL FORWARD TO PINCH · CLICK ARTWORK TO INSPECT · DROP IMAGE TO HANG',
    SOLID: 'DRAG TO TURN · SCROLL TO WALK · CLICK ARTWORK TO INSPECT',
    FAN: 'DRAG OR SCROLL TO SPIN · CLICK ARTWORK TO INSPECT',
    WARP: 'SCROLL TO WALK · DRAG TO WARP · CLICK ARTWORK TO INSPECT',
    MASP: 'SCROLL GLASS EASELS · DRAG TO LOOK · CLICK ARTWORK TO INSPECT',
    LOUVRE: 'SCROLL GRAND CORRIDOR · DRAG TO LOOK · CLICK ARTWORK TO INSPECT',
    ORANGERIE: 'DRAG OR SCROLL OVAL ROOM · CLICK ARTWORK TO INSPECT',
    BARNES: 'DRAG OR SCROLL ENSEMBLE WALLS · CLICK ARTWORK TO INSPECT'
  };

  const DEFAULT_ROOMS: GalleryRoomInfo[] = [
    { code: '01', name: 'RAUM 01 · KONSTRUKTIVE KUNST', sort_order: 1, created_at: '' },
    { code: '02', name: 'RAUM 02 · SKULPTUREN', sort_order: 2, created_at: '' },
    { code: '03', name: 'RAUM 03 · MINIMALISMUS', sort_order: 3, created_at: '' },
    { code: '04', name: 'RAUM 04 · GRAFIK & TYPOGRAFIE', sort_order: 4, created_at: '' }
  ];

  const DEFAULT_SETTINGS: GallerySettings = {
    atmosphere: 'juno_theme',
    zen_mode: false,
    show_samples: true,
    sketch_placard_enabled: false,
    raytrace_enabled: false,
    lod_enabled: true,
    reflect_strength: 68,
    marble_roughness: 18,
    floor_visible: true,
    marble_style: 'CARRARA',
    midline_inches: 57,
    fabric_strength: 100,
    base_fov: 44,
    default_mode: 'ORBIT',
    room_names: {
      '01': 'RAUM 01 · KONSTRUKTIVE KUNST',
      '02': 'RAUM 02 · SKULPTUREN',
      '03': 'RAUM 03 · MINIMALISMUS',
      '04': 'RAUM 04 · GRAFIK & TYPOGRAFIE'
    }
  };

  let canvasHost = $state<HTMLDivElement | null>(null);
  let fileInputEl = $state<HTMLInputElement | null>(null);
  let labelInputEl = $state<HTMLInputElement | null>(null);

  let engine: GalleryEngine | null = null;
  let activeTab = $state<GalleryTab>('3d');
  let userItems = $state<GalleryItem[]>([]);
  let rooms = $state<GalleryRoomInfo[]>([...DEFAULT_ROOMS]);
  let settings = $state<GallerySettings>({
    ...DEFAULT_SETTINGS,
    room_names: { ...DEFAULT_SETTINGS.room_names }
  });
  let hud = $state<GalleryHudSnapshot>({
    artworks: [],
    activeIdx: 0,
    focusedIdx: -1,
    hoveredIdx: -1,
    labelIdx: -1,
    mode: 'ORBIT',
    filter: 'ALL'
  });

  let hintFaded = $state(false);
  let settingsOpen = $state(false);

  // Drag & Drop / Upload Modal state
  let dragDepth = $state(0);
  let uploadOpen = $state(false);
  let uploadFile = $state<File | null>(null);
  let uploadPreviewUrl = $state<string | null>(null);
  let uploadMeta = $state('NO FILE SELECTED');
  let uploadTitle = $state('');
  let uploadYear = $state(String(new Date().getFullYear()));
  let uploadDescription = $state('');
  let uploadRoom = $state<GalleryRoom>('01');
  let uploadBusy = $state(false);

  // Edit Artwork Modal state
  let editingItem = $state<GalleryItem | null>(null);
  let editBusy = $state(false);

  // Confirmation Modal state (Move Placement, Delete Artwork, Delete Room)
  type ConfirmDialogState =
    | { kind: 'move'; item: GalleryItem; targetRoom: string; targetLabel: string }
    | { kind: 'delete_art'; item: GalleryItem }
    | { kind: 'delete_room'; room: GalleryRoomInfo; count: number };

  let confirmDialog = $state<ConfirmDialogState | null>(null);
  let confirmBusy = $state(false);

  let persistTimer: ReturnType<typeof setTimeout> | null = null;

  const activeJunoTheme = $derived(THEMES[themeKey] ?? THEMES.paul);
  const isJunoSynced = $derived(
    settings.atmosphere === 'juno_theme' || settings.atmosphere === 'match_theme'
  );
  const isDarkAtmosphere = $derived(
    settings.atmosphere === 'dark_gallery' || (isJunoSynced && activeJunoTheme.scheme === 'dark')
  );

  const surfaceVars = $derived.by(() => {
    if (isJunoSynced) {
      const dark = activeJunoTheme.scheme === 'dark';
      return {
        bg: activeJunoTheme.bg,
        ink: activeJunoTheme.ink,
        muted: activeJunoTheme.muted,
        accent: dark ? activeJunoTheme.accent : activeJunoTheme.brand,
        veil: dark ? 'rgba(10, 14, 24, 0.88)' : 'rgba(222, 234, 246, 0.92)',
        drop: dark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(16, 32, 51, 0.08)',
        line: dark ? 'rgba(255, 255, 255, 0.18)' : 'rgba(16, 32, 51, 0.24)'
      };
    }
    if (settings.atmosphere === 'dark_gallery') {
      return {
        bg: '#0E0F12',
        ink: '#F2F3F5',
        muted: '#9EA3AE',
        accent: '#E8A148',
        veil: 'rgba(14, 15, 18, 0.92)',
        drop: 'rgba(255, 255, 255, 0.06)',
        line: 'rgba(255, 255, 255, 0.18)'
      };
    }
    if (settings.atmosphere === 'museum_warm') {
      return {
        bg: '#F2ECE1',
        ink: '#221C16',
        muted: '#61564A',
        accent: '#9C4A22',
        veil: 'rgba(242, 236, 225, 0.94)',
        drop: 'rgba(34, 28, 22, 0.06)',
        line: 'rgba(34, 28, 22, 0.2)'
      };
    }
    if (settings.atmosphere === 'louvre_stone') {
      return {
        bg: '#E4DFD5',
        ink: '#1E1B18',
        muted: '#59534B',
        accent: '#8A5A2B',
        veil: 'rgba(228, 223, 213, 0.94)',
        drop: 'rgba(30, 27, 24, 0.07)',
        line: 'rgba(30, 27, 24, 0.22)'
      };
    }
    // swiss_white
    return {
      bg: '#FAFAFA',
      ink: '#111111',
      muted: '#595959',
      accent: '#E30613',
      veil: 'rgba(250, 250, 250, 0.94)',
      drop: '#F1F1EC',
      line: 'rgba(17, 17, 17, 0.2)'
    };
  });

  const focusedArtwork = $derived<GalleryDisplayArtwork | null>(
    hud.focusedIdx >= 0 && hud.focusedIdx < hud.artworks.length ? hud.artworks[hud.focusedIdx] : null
  );

  const roomItemCounts = $derived.by(() => {
    const counts: Record<string, number> = {};
    for (const item of userItems) {
      counts[item.room] = (counts[item.room] ?? 0) + 1;
    }
    return counts;
  });

  const closetCount = $derived(roomItemCounts[GALLERY_CLOSET_ROOM] ?? 0);

  const roomSubtitle = $derived.by(() => {
    if (activeTab === 'closet') return `2D CLOSET & ARCHIVE · ${userItems.length} WORKS`;
    if (hud.filter === 'ALL') return 'ALL 3D ROOMS';
    const found = rooms.find((r) => r.code === hud.filter);
    return found ? found.name : settings.room_names[hud.filter] || `ROOM ${hud.filter}`;
  });

  function resolveRoomLabel(code: string): string {
    if (code === GALLERY_CLOSET_ROOM) return 'CLOSET (2D STORAGE)';
    const found = rooms.find((r) => r.code === code);
    return found ? found.name : settings.room_names[code] || `ROOM ${code}`;
  }

  function switchTab(next: GalleryTab) {
    if (activeTab === next) return;
    activeTab = next;
    if (next === 'closet') {
      engine?.pause();
    } else {
      engine?.resume();
    }
  }

  function schedulePersist(patch: Partial<GallerySettings>, immediate = false) {
    if (persistTimer) clearTimeout(persistTimer);
    const run = () => {
      void updateGallerySettings(patch).catch((err) => {
        onNotify(err instanceof Error ? err.message : 'Failed to save gallery settings.');
      });
    };
    if (immediate) {
      run();
    } else {
      persistTimer = setTimeout(run, 180);
    }
  }

  function applyAndSaveSettings(patch: Partial<GallerySettings>, immediate = false) {
    settings = {
      ...settings,
      ...patch,
      room_names: patch.room_names ? { ...settings.room_names, ...patch.room_names } : settings.room_names
    };
    engine?.applySettings(settings, activeJunoTheme);
    if ('show_samples' in patch) {
      engine?.syncCollection(userItems, settings.show_samples);
    }
    if ('zen_mode' in patch) {
      onZenChange(settings.zen_mode);
    }
    schedulePersist(patch, immediate);
  }

  function setAtmosphere(next: GalleryAtmosphere) {
    let autoMarble: GalleryMarbleStyle = settings.marble_style;
    if (next === 'juno_theme' || next === 'match_theme') {
      autoMarble = activeJunoTheme.scheme === 'dark' ? 'NERO' : 'CARRARA';
    } else if (next === 'dark_gallery') {
      autoMarble = 'NERO';
    } else if (next === 'museum_warm' || next === 'louvre_stone') {
      autoMarble = 'TRAVERTINE';
    } else {
      autoMarble = 'CARRARA';
    }
    applyAndSaveSettings({ atmosphere: next, marble_style: autoMarble }, true);
  }

  async function handleResetDefaults() {
    try {
      const res = await resetGallerySettings();
      settings = res.settings;
      const refreshed = await getGallery();
      rooms = refreshed.rooms.length > 0 ? refreshed.rooms : [...DEFAULT_ROOMS];
      engine?.applySettings(settings, activeJunoTheme);
      engine?.setMode(settings.default_mode);
      engine?.syncCollection(userItems, settings.show_samples);
      onZenChange(settings.zen_mode);
      onNotify('Gallery sub-settings reset to defaults.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not reset gallery defaults.');
    }
  }

  // ------------------------------------------------------------------
  // Dynamic Room Manager CRUD
  // ------------------------------------------------------------------
  async function handleCreateRoom(name: string) {
    try {
      const res = await createGalleryRoom({ name });
      rooms = res.rooms;
      settings = {
        ...settings,
        room_names: Object.fromEntries(res.rooms.map((r) => [r.code, r.name]))
      };
      onNotify(`Created Room ${res.room.code} (${res.room.name}).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create room.');
    }
  }

  async function handleRenameRoom(code: string, name: string) {
    try {
      const res = await renameGalleryRoom(code, name);
      rooms = res.rooms;
      settings = {
        ...settings,
        room_names: Object.fromEntries(res.rooms.map((r) => [r.code, r.name]))
      };
      onNotify(`Renamed Room ${code}.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not rename room.');
    }
  }

  function requestDeleteRoom(room: GalleryRoomInfo) {
    confirmDialog = {
      kind: 'delete_room',
      room,
      count: roomItemCounts[room.code] ?? 0
    };
    engine?.setModalOpen(true);
  }

  // ------------------------------------------------------------------
  // Upload / Hang Artwork Modal & Drag/Drop
  // ------------------------------------------------------------------
  function openUploadModal(preferredRoom?: string) {
    uploadOpen = true;
    settingsOpen = false;
    engine?.setModalOpen(true);
    if (preferredRoom) {
      uploadRoom = preferredRoom;
    } else if (activeTab === 'closet') {
      uploadRoom = GALLERY_CLOSET_ROOM;
    } else if (hud.filter !== 'ALL') {
      uploadRoom = hud.filter;
    } else {
      uploadRoom = rooms[0]?.code ?? '01';
    }
    if (uploadFile) {
      void tick().then(() => labelInputEl?.focus());
    }
  }

  function resetUploadForm() {
    if (uploadPreviewUrl) {
      URL.revokeObjectURL(uploadPreviewUrl);
      uploadPreviewUrl = null;
    }
    uploadFile = null;
    uploadMeta = 'NO FILE SELECTED';
    uploadTitle = '';
    uploadYear = String(new Date().getFullYear());
    uploadDescription = '';
    if (fileInputEl) fileInputEl.value = '';
  }

  function closeUploadModal() {
    uploadOpen = false;
    engine?.setModalOpen(Boolean(editingItem || confirmDialog));
    resetUploadForm();
  }

  function inspectImageFile(file: File) {
    if (!file || !file.type.startsWith('image/')) {
      uploadMeta = 'PLEASE SELECT AN IMAGE FILE (PNG, JPG, WEBP)';
      return;
    }
    if (uploadPreviewUrl) URL.revokeObjectURL(uploadPreviewUrl);
    const url = URL.createObjectURL(file);
    uploadPreviewUrl = url;
    uploadFile = file;

    const img = new Image();
    img.onload = () => {
      const w = img.naturalWidth;
      const h = img.naturalHeight;
      const aspect = w / Math.max(1, h);
      let formatTag = 'SQUARE';
      if (w === 2560 && h === 1440) formatTag = '16:9 WIDE CANVAS';
      else if (w === 1223 && h === 2700) formatTag = 'TALL VERTICAL CANVAS';
      else if (aspect > 1.15) formatTag = 'LANDSCAPE';
      else if (aspect < 0.85) formatTag = 'PORTRAIT';
      uploadMeta = `${w} × ${h} PX · ${formatTag}`;

      if (!uploadTitle.trim()) {
        const cleaned = file.name
          .replace(/\.[^/.]+$/, '')
          .replace(/[_-]+/g, ' ')
          .trim()
          .slice(0, 64)
          .toUpperCase();
        uploadTitle = cleaned || 'UNTITLED STUDY';
      }
      if (!uploadOpen) {
        openUploadModal();
      } else {
        void tick().then(() => {
          labelInputEl?.focus();
          labelInputEl?.select();
        });
      }
    };
    img.onerror = () => {
      uploadMeta = 'COULD NOT LOAD IMAGE';
      uploadFile = null;
    };
    img.src = url;
  }

  async function confirmHangArtwork() {
    if (!uploadFile || uploadBusy) return;
    uploadBusy = true;
    try {
      const res = await uploadGalleryArtwork(uploadFile, {
        title: (uploadTitle.trim() || 'UNTITLED STUDY').toUpperCase(),
        year: (uploadYear.trim() || String(new Date().getFullYear())).slice(0, 8),
        description: uploadDescription.trim(),
        room: uploadRoom
      });
      userItems = [...userItems, res.item];
      closeUploadModal();
      const focusId = res.item.room === GALLERY_CLOSET_ROOM ? undefined : res.item.id;
      engine?.syncCollection(userItems, settings.show_samples, focusId);
      onNotify(
        res.item.room === GALLERY_CLOSET_ROOM
          ? `Stored "${res.item.title}" in Closet.`
          : `Hung "${res.item.title}" in Room ${res.item.room}.`
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to upload artwork.');
    } finally {
      uploadBusy = false;
    }
  }

  // ------------------------------------------------------------------
  // Edit Details, Move Placement & Confirmation Flows
  // ------------------------------------------------------------------
  function openEditModalForItem(item: GalleryItem) {
    editingItem = item;
    settingsOpen = false;
    engine?.setModalOpen(true);
  }

  function openEditFromPlacard(art: GalleryDisplayArtwork) {
    if (!art.isUser || !art.dbId) return;
    const found = userItems.find((i) => i.id === art.dbId);
    if (found) openEditModalForItem(found);
  }

  function closeEditModal() {
    editingItem = null;
    if (!confirmDialog && !uploadOpen) {
      engine?.setModalOpen(false);
    }
  }

  async function handleSaveDetails(payload: { title: string; year: string; description: string }) {
    if (!editingItem || editBusy) return;
    editBusy = true;
    try {
      const res = await updateGalleryArtwork(editingItem.id, payload);
      userItems = userItems.map((i) => (i.id === res.item.id ? res.item : i));
      closeEditModal();
      const focusId =
        activeTab === '3d' && res.item.room !== GALLERY_CLOSET_ROOM ? res.item.id : undefined;
      engine?.syncCollection(userItems, settings.show_samples, focusId);
      onNotify(`Updated "${res.item.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not update artwork.');
    } finally {
      editBusy = false;
    }
  }

  function requestMoveArtwork(targetRoom: string, targetLabel: string) {
    if (!editingItem) return;
    confirmDialog = {
      kind: 'move',
      item: editingItem,
      targetRoom,
      targetLabel
    };
    engine?.setModalOpen(true);
  }

  function requestDeleteArtwork(item: GalleryItem) {
    confirmDialog = { kind: 'delete_art', item };
    engine?.setModalOpen(true);
  }

  function requestDeleteFromPlacard(art: GalleryDisplayArtwork) {
    if (!art.isUser || !art.dbId) return;
    const found = userItems.find((i) => i.id === art.dbId);
    if (found) requestDeleteArtwork(found);
  }

  function closeConfirmDialog() {
    confirmDialog = null;
    if (!editingItem && !uploadOpen) {
      engine?.setModalOpen(false);
    }
  }

  async function executeConfirmDialog() {
    if (!confirmDialog || confirmBusy) return;
    confirmBusy = true;
    const dlg = confirmDialog;
    try {
      if (dlg.kind === 'move') {
        const res = await updateGalleryArtwork(dlg.item.id, { room: dlg.targetRoom });
        userItems = userItems.map((i) => (i.id === res.item.id ? res.item : i));
        confirmDialog = null;
        editingItem = null;
        engine?.setModalOpen(false);
        const focusId =
          activeTab === '3d' && res.item.room !== GALLERY_CLOSET_ROOM ? res.item.id : undefined;
        engine?.syncCollection(userItems, settings.show_samples, focusId);
        onNotify(
          res.item.room === GALLERY_CLOSET_ROOM
            ? `Moved "${res.item.title}" to Closet.`
            : `Moved "${res.item.title}" to ${dlg.targetLabel}.`
        );
      } else if (dlg.kind === 'delete_art') {
        await deleteGalleryArtwork(dlg.item.id);
        userItems = userItems.filter((i) => i.id !== dlg.item.id);
        if (editingItem?.id === dlg.item.id) editingItem = null;
        confirmDialog = null;
        engine?.setModalOpen(false);
        engine?.syncCollection(userItems, settings.show_samples);
        onNotify(`Deleted "${dlg.item.title}".`);
      } else if (dlg.kind === 'delete_room') {
        const res = await deleteGalleryRoom(dlg.room.code);
        rooms = res.rooms;
        settings = {
          ...settings,
          room_names: Object.fromEntries(res.rooms.map((r) => [r.code, r.name]))
        };
        // Reassign affected local items to CLOSET immediately
        userItems = userItems.map((i) =>
          i.room === dlg.room.code ? { ...i, room: GALLERY_CLOSET_ROOM } : i
        );
        if (hud.filter === dlg.room.code) {
          engine?.setFilter('ALL');
        }
        confirmDialog = null;
        engine?.setModalOpen(Boolean(editingItem || uploadOpen));
        engine?.syncCollection(userItems, settings.show_samples);
        onNotify(
          res.reassigned_to_closet > 0
            ? `Deleted Room ${dlg.room.code}. ${res.reassigned_to_closet} artwork(s) safely moved to Closet.`
            : `Deleted Room ${dlg.room.code}.`
        );
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Action failed.');
    } finally {
      confirmBusy = false;
    }
  }

  function handleInspectIn3D(item: GalleryItem) {
    if (item.room === GALLERY_CLOSET_ROOM) return;
    switchTab('3d');
    engine?.syncCollection(userItems, settings.show_samples, item.id);
  }

  // Window drag & drop + Escape handling
  function handleDragEnter(e: DragEvent) {
    if (!e.dataTransfer || !Array.from(e.dataTransfer.types).includes('Files')) return;
    e.preventDefault();
    dragDepth += 1;
  }

  function handleDragOver(e: DragEvent) {
    if (!e.dataTransfer || !Array.from(e.dataTransfer.types).includes('Files')) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
  }

  function handleDragLeave(e: DragEvent) {
    if (!e.dataTransfer || !Array.from(e.dataTransfer.types).includes('Files')) return;
    e.preventDefault();
    dragDepth = Math.max(0, dragDepth - 1);
  }

  function handleDrop(e: DragEvent) {
    if (!e.dataTransfer?.files?.length) return;
    e.preventDefault();
    dragDepth = 0;
    inspectImageFile(e.dataTransfer.files[0]);
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      if (confirmDialog) {
        closeConfirmDialog();
      } else if (uploadOpen) {
        closeUploadModal();
      } else if (editingItem) {
        closeEditModal();
      } else if (settingsOpen) {
        settingsOpen = false;
      }
    }
  }

  // Sync automatically whenever Juno's global theme changes while `juno_theme` is active
  $effect(() => {
    const t = activeJunoTheme;
    if (isJunoSynced && engine) {
      engine.applySettings(settings, t);
    }
  });

  onMount(() => {
    if (!canvasHost) return;
    engine = new GalleryEngine({
      container: canvasHost,
      initialSettings: settings,
      initialTheme: activeJunoTheme,
      onHudChange: (snap) => {
        hud = snap;
      },
      onInteract: () => {
        hintFaded = true;
      }
    });

    const unregGallery = engineScheduler.registerEngine({
      id: 'gallery-3d',
      activePages: ['gallery'],
      pause: () => engine?.pause(),
      resume: () => {
        if (activeTab === '3d') engine?.resume();
      },
      dispose: () => {
        engine?.dispose();
        engine = null;
      }
    });

    window.addEventListener('dragenter', handleDragEnter);
    window.addEventListener('dragover', handleDragOver);
    window.addEventListener('dragleave', handleDragLeave);
    window.addEventListener('drop', handleDrop);
    window.addEventListener('keydown', handleWindowKeydown);

    let unmounted = false;

    void (async () => {
      try {
        const data = await getGallery();
        if (unmounted) return;
        userItems = data.items;
        rooms = data.rooms && data.rooms.length > 0 ? data.rooms : [...DEFAULT_ROOMS];
        settings = data.settings;
        onZenChange(settings.zen_mode);
        engine?.applySettings(settings, activeJunoTheme);
        engine?.setMode(settings.default_mode);
        engine?.syncCollection(userItems, settings.show_samples);
      } catch {
        if (unmounted) return;
        engine?.syncCollection([], true);
      }
    })();

    return () => {
      unmounted = true;
      unregGallery();
    };
  });

  onDestroy(() => {
    if (persistTimer) clearTimeout(persistTimer);
    if (uploadPreviewUrl) URL.revokeObjectURL(uploadPreviewUrl);
    window.removeEventListener('dragenter', handleDragEnter);
    window.removeEventListener('dragover', handleDragOver);
    window.removeEventListener('dragleave', handleDragLeave);
    window.removeEventListener('drop', handleDrop);
    window.removeEventListener('keydown', handleWindowKeydown);
    onZenChange(false);
    engine?.dispose();
    engine = null;
  });
</script>

<section
  class="gallery-shell"
  class:zen={settings.zen_mode}
  class:dark-surface={isDarkAtmosphere}
  style="
    --g-bg: {surfaceVars.bg};
    --g-ink: {surfaceVars.ink};
    --g-muted: {surfaceVars.muted};
    --g-accent: {surfaceVars.accent};
    --g-veil: {surfaceVars.veil};
    --g-drop: {surfaceVars.drop};
    --g-line: {surfaceVars.line};
  "
>
  <!-- Full-Viewport Three.js Canvas Host (paused at 0% GPU while Closet tab is active) -->
  <div class="canvas-host" class:hidden-canvas={activeTab === 'closet'} bind:this={canvasHost}></div>

  <!-- Zero-3D 2D Pinterest-Style Closet Masonry Tab -->
  {#if activeTab === 'closet'}
    <GalleryCloset
      items={userItems}
      {rooms}
      onUpload={(preferred) => openUploadModal(preferred)}
      onEdit={openEditModalForItem}
      onDelete={requestDeleteArtwork}
      onInspectIn3D={handleInspectIn3D}
    />
  {/if}

  <!-- Top-Left: Main Tab Switcher (3D Gallery | Closet) & Subtitle -->
  <header class="hud-bar top-left">
    <div class="tab-switcher" role="tablist" aria-label="Gallery View Mode">
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === '3d'}
        class="tab-pill"
        class:active={activeTab === '3d'}
        onclick={() => switchTab('3d')}
      >
        <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M12 2L2 7l10 5 10-5-10-5z" />
          <path d="M2 17l10 5 10-5" />
          <path d="M2 12l10 5 10-5" />
        </svg>
        <span>3D Gallery</span>
      </button>

      <button
        type="button"
        role="tab"
        aria-selected={activeTab === 'closet'}
        class="tab-pill"
        class:active={activeTab === 'closet'}
        onclick={() => switchTab('closet')}
      >
        <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="3" y="3" width="7" height="9" rx="1" />
          <rect x="14" y="3" width="7" height="5" rx="1" />
          <rect x="14" y="12" width="7" height="9" rx="1" />
          <rect x="3" y="16" width="7" height="5" rx="1" />
        </svg>
        <span>Closet</span>
        {#if closetCount > 0}
          <span class="tab-badge">{closetCount}</span>
        {/if}
      </button>
    </div>

    <span class="room-subtitle">{roomSubtitle}</span>
  </header>

  <!-- Top-Right: Dynamic Room Filter Pills (3D mode) + Icon-First Controls -->
  <nav class="hud-bar top-right" aria-label="Gallery Controls">
    {#if activeTab === '3d'}
      <div class="room-pills">
        <button
          type="button"
          class="ui-btn"
          class:active={hud.filter === 'ALL'}
          onclick={() => engine?.setFilter('ALL')}
        >
          <span>ALL</span><span class="dot-ind"></span>
        </button>
        {#each rooms as rm (rm.code)}
          <button
            type="button"
            class="ui-btn"
            class:active={hud.filter === rm.code}
            onclick={() => engine?.setFilter(rm.code)}
            title={rm.name}
          >
            <span>{rm.code}</span><span class="dot-ind"></span>
          </button>
        {/each}
      </div>
    {/if}

    <div class="hud-icon-group">
      <button
        type="button"
        class="hud-icon-btn"
        onclick={() => openUploadModal()}
        title="Upload artwork"
        aria-label="Upload artwork"
      >
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="12" y1="5" x2="12" y2="19" />
          <line x1="5" y1="12" x2="19" y2="12" />
        </svg>
      </button>

      <button
        type="button"
        class="hud-icon-btn"
        class:active={settings.zen_mode}
        onclick={() => applyAndSaveSettings({ zen_mode: !settings.zen_mode }, true)}
        title="Toggle Zen / Fullscreen"
        aria-label="Toggle Zen / Fullscreen"
      >
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="15 3 21 3 21 9" />
          <polyline points="9 21 3 21 3 15" />
          <line x1="21" y1="3" x2="14" y2="10" />
          <line x1="3" y1="21" x2="10" y2="14" />
        </svg>
      </button>

      <button
        type="button"
        class="hud-icon-btn"
        class:active={settingsOpen}
        onclick={() => (settingsOpen = !settingsOpen)}
        title="Gallery Sub-Settings"
        aria-label="Gallery Sub-Settings"
      >
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
        </svg>
      </button>
    </div>
  </nav>

  <!-- 3D-Only Bottom HUD, Tick Index & Clean Focused Description Placard -->
  {#if activeTab === '3d'}
    <div class="hud-bar bottom-left" class:faded={hintFaded}>
      {MODE_HINTS[hud.mode]}
    </div>

    <nav class="hud-bar bottom-right" aria-label="Quick Layout Switcher">
      {#each QUICK_MODES as m}
        <button
          type="button"
          class="ui-btn"
          class:active={hud.mode === m}
          onclick={() => {
            engine?.setMode(m);
            applyAndSaveSettings({ default_mode: m }, true);
          }}
        >
          <span>{m}</span><span class="dot-ind"></span>
        </button>
      {/each}
    </nav>

    <!-- Focused Description Placard ONLY when user clicks an artwork (zero floating 3D labels) -->
    {#if focusedArtwork}
      <GalleryPlacard
        artwork={focusedArtwork}
        roomLabel={resolveRoomLabel(focusedArtwork.room)}
        sketchEnabled={settings.sketch_placard_enabled}
        onPrev={() => engine?.navigateStep(-1)}
        onNext={() => engine?.navigateStep(1)}
        onEdit={() => openEditFromPlacard(focusedArtwork)}
        onDelete={() => requestDeleteFromPlacard(focusedArtwork)}
        onClose={() => engine?.clearFocus()}
      />
    {/if}

    <!-- Far-Right Vertical Micro-Tick Index -->
    <div class="tick-index" aria-label="Artwork Index">
      {#each hud.artworks as art, idx (art.key)}
        {@const matches = hud.filter === 'ALL' || art.room === hud.filter}
        {@const isCurrent = idx === (hud.focusedIdx !== -1 ? hud.focusedIdx : hud.activeIdx)}
        <button
          type="button"
          class="tick-item"
          class:active={isCurrent}
          class:dimmed={!matches}
          title="{art.code} — {art.title}"
          onclick={() => engine?.navigateToPanel(idx)}
        >
          <span class="tick-bar"></span>
        </button>
      {/each}
    </div>

    {#if hud.artworks.length === 0}
      <div class="empty-gallery">
        <div class="drop-title">
          <span class="accent-dot"></span>
          <span>3D GALLERY EMPTY</span>
        </div>
        <div class="drop-sub">DROP AN IMAGE OR CLICK + TO HANG YOUR FIRST WORK</div>
      </div>
    {/if}
  {/if}

  <!-- Full-Screen Drag & Drop Veil -->
  <div class="drop-overlay" class:active={dragDepth > 0 && !uploadOpen} aria-hidden={dragDepth === 0}>
    <div class="drop-title">
      <span class="accent-dot"></span>
      <span>DROP ARTWORK TO HANG OR STORE</span>
    </div>
    <div class="drop-sub">PRESERVES NATURAL ASPECT RATIO · PNG / JPG / WEBP</div>
  </div>

  <!-- Upload Artwork Modal (supports 3D rooms + Closet + Description) -->
  {#if uploadOpen}
    <div class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="uploadModalTitle">
      <div class="upload-sheet">
        <div class="upload-header">
          <span id="uploadModalTitle">ADD ARTWORK</span>
          <button type="button" class="action-secondary" onclick={closeUploadModal}>ESC</button>
        </div>

        <div
          class="upload-dropzone"
          class:has-image={Boolean(uploadPreviewUrl)}
          role="button"
          tabindex="0"
          onclick={() => fileInputEl?.click()}
          onkeydown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              fileInputEl?.click();
            }
          }}
        >
          <input
            bind:this={fileInputEl}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif,image/bmp"
            hidden
            onchange={(e) => {
              const files = (e.currentTarget as HTMLInputElement).files;
              if (files && files[0]) inspectImageFile(files[0]);
            }}
          />
          {#if uploadPreviewUrl}
            <img src={uploadPreviewUrl} alt="Artwork preview" />
          {:else}
            <div class="dropzone-prompt">
              <div class="drop-title">
                <span class="accent-dot"></span>
                <span>DROP IMAGE OR CLICK TO BROWSE</span>
              </div>
              <div class="drop-sub">PNG / JPG / WEBP · ANY ASPECT RATIO</div>
            </div>
          {/if}
        </div>

        <div class="upload-meta">{uploadMeta}</div>

        <div class="upload-fields">
          <div class="field-group">
            <label class="field-label" for="artLabelInput">TITLE</label>
            <input
              id="artLabelInput"
              bind:this={labelInputEl}
              bind:value={uploadTitle}
              class="glass-input"
              type="text"
              placeholder="UNTITLED STUDY"
              maxlength="64"
              autocomplete="off"
            />
          </div>
          <div class="field-group">
            <label class="field-label" for="artYearInput">YEAR</label>
            <input
              id="artYearInput"
              bind:value={uploadYear}
              class="glass-input"
              type="text"
              maxlength="8"
              autocomplete="off"
            />
          </div>
        </div>

        <div class="field-group">
          <label class="field-label" for="artDescInput">DESCRIPTION (OPTIONAL)</label>
          <textarea
            id="artDescInput"
            bind:value={uploadDescription}
            class="glass-textarea"
            rows="2"
            maxlength="2000"
            placeholder="Curatorial note, medium, or provenance…"
          ></textarea>
        </div>

        <div class="field-group">
          <label class="field-label" for="uploadDestSelect">DESTINATION</label>
          <select id="uploadDestSelect" class="glass-select" bind:value={uploadRoom}>
            {#each rooms as rm (rm.code)}
              <option value={rm.code}>Room {rm.code} · {rm.name}</option>
            {/each}
            <option value={GALLERY_CLOSET_ROOM}>Closet (2D Storage — Zero 3D)</option>
          </select>
        </div>

        <div class="upload-actions">
          <button type="button" class="action-secondary" onclick={closeUploadModal}>CANCEL</button>
          <button
            type="button"
            class="action-primary"
            disabled={!uploadFile || uploadBusy}
            onclick={confirmHangArtwork}
          >
            {uploadBusy
              ? 'SAVING…'
              : uploadRoom === GALLERY_CLOSET_ROOM
                ? 'STORE IN CLOSET'
                : 'HANG IN ROOM'}
          </button>
        </div>
      </div>
    </div>
  {/if}

  <!-- Edit Label, Description & Move Placement Modal -->
  {#if editingItem}
    <GalleryEditModal
      item={editingItem}
      {rooms}
      busy={editBusy || confirmBusy}
      onSaveDetails={handleSaveDetails}
      onRequestMove={requestMoveArtwork}
      onRequestDelete={() => editingItem && requestDeleteArtwork(editingItem)}
      onClose={closeEditModal}
    />
  {/if}

  <!-- Confirmation Modal (Move to Room / Move to Closet / Delete Artwork / Delete Room) -->
  {#if confirmDialog}
    <div class="modal-backdrop confirm-layer" role="dialog" aria-modal="true" aria-labelledby="confirmTitle">
      <div class="confirm-card">
        {#if confirmDialog.kind === 'move'}
          <h3 id="confirmTitle" class="confirm-title">
            {confirmDialog.targetRoom === GALLERY_CLOSET_ROOM
              ? 'Move to Closet?'
              : `Move to Room ${confirmDialog.targetRoom}?`}
          </h3>
          <p class="confirm-body">
            Move <strong>{confirmDialog.item.title}</strong> to
            <strong>{confirmDialog.targetLabel}</strong> and re-balance the gallery?
          </p>
          <div class="confirm-actions">
            <button type="button" class="action-secondary" disabled={confirmBusy} onclick={closeConfirmDialog}>
              CANCEL
            </button>
            <button type="button" class="action-primary" disabled={confirmBusy} onclick={executeConfirmDialog}>
              {confirmBusy ? 'MOVING…' : 'CONFIRM MOVE'}
            </button>
          </div>
        {:else if confirmDialog.kind === 'delete_art'}
          <h3 id="confirmTitle" class="confirm-title">Delete Artwork?</h3>
          <p class="confirm-body">
            Permanently remove <strong>{confirmDialog.item.title}</strong> from your gallery and disk? This cannot be undone.
          </p>
          <div class="confirm-actions">
            <button type="button" class="action-secondary" disabled={confirmBusy} onclick={closeConfirmDialog}>
              CANCEL
            </button>
            <button type="button" class="action-danger" disabled={confirmBusy} onclick={executeConfirmDialog}>
              {confirmBusy ? 'DELETING…' : 'DELETE'}
            </button>
          </div>
        {:else if confirmDialog.kind === 'delete_room'}
          <h3 id="confirmTitle" class="confirm-title">Delete Room {confirmDialog.room.code}?</h3>
          <p class="confirm-body">
            Delete <strong>{confirmDialog.room.name}</strong>?
            {#if confirmDialog.count > 0}
              Its <strong>{confirmDialog.count}</strong> artwork(s) will be safely moved to
              <strong>Closet</strong> (never deleted).
            {:else}
              This room has no artworks inside.
            {/if}
          </p>
          <div class="confirm-actions">
            <button type="button" class="action-secondary" disabled={confirmBusy} onclick={closeConfirmDialog}>
              CANCEL
            </button>
            <button type="button" class="action-danger" disabled={confirmBusy} onclick={executeConfirmDialog}>
              {confirmBusy ? 'DELETING…' : 'DELETE ROOM'}
            </button>
          </div>
        {/if}
      </div>
    </div>
  {/if}

  <!-- Dedicated Gallery-Only Sub-Settings Drawer -->
  <GallerySubSettings
    open={settingsOpen}
    {settings}
    activeMode={hud.mode}
    {rooms}
    {roomItemCounts}
    onClose={() => (settingsOpen = false)}
    onSelectMode={(m) => engine?.setMode(m)}
    onUpdateSettings={applyAndSaveSettings}
    onSelectAtmosphere={setAtmosphere}
    onCreateRoom={handleCreateRoom}
    onRenameRoom={handleRenameRoom}
    onRequestDeleteRoom={requestDeleteRoom}
    onResetDefaults={handleResetDefaults}
  />
</section>

<style>
  .gallery-shell {
    position: fixed;
    top: 44px;
    bottom: 28px;
    left: 72px;
    right: 0;
    z-index: 25;
    overflow: hidden;
    background: var(--g-bg);
    color: var(--g-ink);
    font-family: system-ui, 'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif;
    user-select: none;
    transition: left 240ms ease, background-color 260ms ease;
  }

  .gallery-shell.zen {
    left: 0;
  }

  @media (max-width: 767px) {
    .gallery-shell {
      top: 84px;
      left: 0;
    }
  }

  .canvas-host {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    touch-action: none;
    cursor: grab;
  }

  .canvas-host.hidden-canvas {
    visibility: hidden;
    pointer-events: none;
  }

  .canvas-host:active {
    cursor: grabbing;
  }

  .hud-bar {
    position: absolute;
    z-index: 22;
    font-size: 11px;
    font-weight: 500;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    font-variant-numeric: tabular-nums;
    pointer-events: none;
  }

  .top-left {
    top: 16px;
    left: 22px;
    display: flex;
    align-items: center;
    gap: 14px;
    pointer-events: auto;
  }

  .tab-switcher {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px;
    border-radius: 999px;
    background: var(--g-veil);
    border: 1px solid var(--g-line);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
  }

  .tab-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--g-muted);
    transition: all 160ms ease;
  }

  .tab-pill:hover {
    color: var(--g-ink);
  }

  .tab-pill.active {
    background: var(--brand);
    color: var(--brand-ink);
  }

  .tab-badge {
    font-size: 9.5px;
    padding: 1px 5px;
    border-radius: 999px;
    background: color-mix(in srgb, currentColor 18%, transparent);
  }

  .room-subtitle {
    color: var(--g-muted);
    font-size: 10px;
    font-weight: 500;
    letter-spacing: 0.18em;
    pointer-events: none;
  }

  @media (max-width: 960px) {
    .room-subtitle {
      display: none;
    }
  }

  .top-right {
    top: 16px;
    right: 28px;
    display: flex;
    align-items: center;
    gap: 14px;
    pointer-events: auto;
  }

  .room-pills {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 4px 12px;
    border-radius: 999px;
    background: var(--g-veil);
    border: 1px solid var(--g-line);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    max-width: 360px;
    overflow-x: auto;
  }

  .hud-icon-group {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }

  .hud-icon-btn {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--g-ink);
    background: var(--g-veil);
    border: 1px solid var(--g-line);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    transition: all 160ms ease;
  }

  .hud-icon-btn:hover {
    border-color: var(--g-accent);
  }

  .hud-icon-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--brand);
  }

  .bottom-left {
    bottom: 18px;
    left: 24px;
    color: var(--g-muted);
    font-size: 9.5px;
    transition: opacity 400ms ease;
  }

  .bottom-left.faded {
    opacity: 0.34;
  }

  .bottom-right {
    bottom: 16px;
    right: 34px;
    display: flex;
    align-items: center;
    gap: 14px;
    pointer-events: auto;
  }

  .ui-btn {
    background: transparent;
    color: var(--g-muted);
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    font-variant-numeric: tabular-nums;
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    padding: 3px 2px;
    transition: color 180ms ease;
    flex-shrink: 0;
  }

  .ui-btn:hover,
  .ui-btn.active {
    color: var(--g-ink);
  }

  .dot-ind {
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background-color: var(--g-accent);
    opacity: 0;
    transition: opacity 180ms ease;
  }

  .ui-btn.active .dot-ind {
    opacity: 1;
  }

  .tick-index {
    position: absolute;
    right: 12px;
    top: 50%;
    transform: translateY(-50%);
    z-index: 20;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 6px;
    max-height: 68%;
    overflow-y: auto;
  }

  .tick-item {
    padding: 3px 0 3px 12px;
    display: flex;
    align-items: center;
  }

  .tick-bar {
    width: 8px;
    height: 1.5px;
    background-color: var(--g-line);
    transition: width 180ms ease, background-color 180ms ease;
  }

  .tick-item:hover .tick-bar {
    width: 14px;
    background-color: var(--g-ink);
  }

  .tick-item.active .tick-bar {
    width: 18px;
    background-color: var(--g-accent);
  }

  .tick-item.dimmed {
    opacity: 0.16;
    pointer-events: none;
  }

  .empty-gallery {
    position: absolute;
    inset: 0;
    z-index: 15;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 10px;
  }

  .accent-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background-color: var(--g-accent);
    flex-shrink: 0;
  }

  .drop-overlay {
    position: absolute;
    inset: 0;
    z-index: 40;
    background: var(--g-veil);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    opacity: 0;
    pointer-events: none;
    transition: opacity 200ms ease;
  }

  .drop-overlay.active {
    opacity: 1;
  }

  .drop-title {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--g-ink);
  }

  .drop-sub {
    font-size: 10px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--g-muted);
  }

  .modal-backdrop {
    position: absolute;
    inset: 0;
    z-index: 50;
    background: var(--g-veil);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }

  .modal-backdrop.confirm-layer {
    z-index: 60;
  }

  .upload-sheet,
  .confirm-card {
    width: 100%;
    max-width: 520px;
    background: color-mix(in srgb, var(--panel) 92%, transparent);
    border: 1px solid var(--g-line);
    border-radius: 16px;
    padding: 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    color: var(--g-ink);
    box-shadow: 0 22px 48px rgba(0, 0, 0, 0.28);
  }

  .confirm-card {
    max-width: 420px;
    gap: 12px;
  }

  .confirm-title {
    margin: 0;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .confirm-body {
    margin: 0;
    font-size: 13px;
    line-height: 1.5;
    color: var(--g-muted);
  }

  .confirm-body strong {
    color: var(--g-ink);
  }

  .confirm-actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 12px;
    margin-top: 6px;
  }

  .upload-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.2em;
  }

  .upload-dropzone {
    width: 100%;
    min-height: 170px;
    max-height: 230px;
    border-radius: 12px;
    border: 1px dashed var(--g-line);
    background: var(--g-drop);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    overflow: hidden;
    padding: 14px;
  }

  .upload-dropzone img {
    max-width: 100%;
    max-height: 200px;
    width: auto;
    height: auto;
    object-fit: contain;
    border-radius: 6px;
  }

  .dropzone-prompt {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    text-align: center;
  }

  .upload-meta {
    font-size: 10px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--g-muted);
  }

  .upload-fields {
    display: grid;
    grid-template-columns: 1fr 100px;
    gap: 14px;
  }

  .field-group {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .field-label {
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--g-muted);
  }

  .glass-input,
  .glass-textarea,
  .glass-select {
    background: color-mix(in srgb, var(--bg) 70%, transparent);
    border: 1px solid var(--g-line);
    border-radius: 9px;
    padding: 8px 11px;
    font-size: 12.5px;
    color: var(--g-ink);
    outline: none;
    font-family: inherit;
  }

  .glass-textarea {
    resize: vertical;
  }

  .glass-input:focus,
  .glass-textarea:focus,
  .glass-select:focus {
    border-color: var(--g-accent);
  }

  .upload-actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-top: 4px;
  }

  .action-primary {
    padding: 8px 16px;
    border-radius: 9px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--brand-ink);
    background: var(--brand);
  }

  .action-primary:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  .action-danger {
    padding: 8px 16px;
    border-radius: 9px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: #ffffff;
    background: #c92626;
  }

  .action-danger:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  .action-secondary {
    color: var(--g-muted);
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.16em;
    padding: 6px 4px;
  }

  .action-secondary:hover:not(:disabled) {
    color: var(--g-ink);
  }
</style>

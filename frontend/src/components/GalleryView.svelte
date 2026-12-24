<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
import { engineScheduler } from '../lib/engineScheduler';
  import {
    deleteGalleryArtwork,
    getGallery,
    resetGallerySettings,
    updateGalleryArtwork,
    updateGallerySettings,
    uploadGalleryArtwork,
    type GalleryAtmosphere,
    type GalleryItem,
    type GalleryMarbleStyle,
    type GalleryRoom,
    type GallerySettings,
    type GallerySpatialMode
  } from '../lib/bridge';
  import {
    GalleryEngine,
    type GalleryDisplayArtwork,
    type GalleryFilter,
    type GalleryHudSnapshot
  } from '../lib/gallery/GalleryEngine';
  import { THEMES, type ThemeKey } from '../lib/themes';

  interface Props {
    themeKey: ThemeKey;
    onZenChange: (zen: boolean) => void;
    onNotify: (msg: string) => void;
  }

  let { themeKey, onZenChange, onNotify }: Props = $props();

  const ROOMS: GalleryRoom[] = ['01', '02', '03', '04'];
  const MODES: GallerySpatialMode[] = ['ORBIT', 'PINCH', 'SOLID', 'FAN', 'WARP'];
  const MODE_HINTS: Record<GallerySpatialMode, string> = {
    ORBIT: 'DRAG OR SCROLL TO ORBIT · DROP IMAGE TO HANG',
    PINCH: 'SCROLL FORWARD TO PINCH · DROP IMAGE TO HANG',
    SOLID: 'DRAG TO TURN · SCROLL TO WALK · DROP IMAGE TO HANG',
    FAN: 'DRAG OR SCROLL TO SPIN · DROP IMAGE TO HANG',
    WARP: 'SCROLL TO WALK · DRAG TO WARP · DROP IMAGE TO HANG'
  };

  const DEFAULT_SETTINGS: GallerySettings = {
    atmosphere: 'swiss_white',
    zen_mode: false,
    show_samples: true,
    raytrace_enabled: true,
    reflect_strength: 68,
    marble_roughness: 18,
    floor_visible: true,
    marble_style: 'CARRARA',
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
  let bulletLabelEl = $state<HTMLDivElement | null>(null);
  let fileInputEl = $state<HTMLInputElement | null>(null);
  let labelInputEl = $state<HTMLInputElement | null>(null);

  let engine: GalleryEngine | null = null;
  let userItems = $state<GalleryItem[]>([]);
  let settings = $state<GallerySettings>({ ...DEFAULT_SETTINGS, room_names: { ...DEFAULT_SETTINGS.room_names } });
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

  // Drag & Drop Hang Modal state
  let dragDepth = $state(0);
  let uploadOpen = $state(false);
  let uploadFile = $state<File | null>(null);
  let uploadPreviewUrl = $state<string | null>(null);
  let uploadMeta = $state('NO FILE SELECTED');
  let uploadTitle = $state('');
  let uploadYear = $state(String(new Date().getFullYear()));
  let uploadRoom = $state<GalleryRoom>('01');
  let uploadBusy = $state(false);

  // Edit User Artwork Modal state
  let editingItem = $state<GalleryItem | null>(null);
  let editTitle = $state('');
  let editYear = $state('');
  let editRoom = $state<GalleryRoom>('01');
  let editBusy = $state(false);

  let persistTimer: ReturnType<typeof setTimeout> | null = null;

  const activeJunoTheme = $derived(THEMES[themeKey] ?? THEMES.paul);
  const isThemeMatch = $derived(settings.atmosphere === 'match_theme');
  const isDarkSurface = $derived(isThemeMatch && activeJunoTheme.scheme === 'dark');

  const activeArtwork = $derived<GalleryDisplayArtwork | null>(
    hud.labelIdx >= 0 && hud.labelIdx < hud.artworks.length ? hud.artworks[hud.labelIdx] : null
  );
  const focusedArtwork = $derived<GalleryDisplayArtwork | null>(
    hud.focusedIdx >= 0 && hud.focusedIdx < hud.artworks.length ? hud.artworks[hud.focusedIdx] : null
  );

  const roomSubtitle = $derived(
    hud.filter === 'ALL' ? 'ALL WORKS' : settings.room_names[hud.filter] || `RAUM ${hud.filter}`
  );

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
    const autoMarble: GalleryMarbleStyle =
      next === 'match_theme' ? (activeJunoTheme.scheme === 'dark' ? 'NERO' : 'CARRARA') : 'CARRARA';
    applyAndSaveSettings({ atmosphere: next, marble_style: autoMarble }, true);
  }

  async function handleResetDefaults() {
    try {
      const res = await resetGallerySettings();
      settings = res.settings;
      engine?.applySettings(settings, activeJunoTheme);
      engine?.setMode(settings.default_mode);
      engine?.syncCollection(userItems, settings.show_samples);
      onZenChange(settings.zen_mode);
      onNotify('Gallery settings reset to Swiss defaults.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not reset gallery defaults.');
    }
  }

  // ------------------------------------------------------------------
  // Hang Artwork Modal & Drag/Drop
  // ------------------------------------------------------------------
  function openUploadModal() {
    uploadOpen = true;
    settingsOpen = false;
    engine?.setModalOpen(true);
    if (hud.filter !== 'ALL') {
      uploadRoom = hud.filter;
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
    if (fileInputEl) fileInputEl.value = '';
  }

  function closeUploadModal() {
    uploadOpen = false;
    engine?.setModalOpen(false);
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
          .slice(0, 48)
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
        year: (uploadYear.trim() || String(new Date().getFullYear())).slice(0, 4),
        room: uploadRoom
      });
      userItems = [...userItems, res.item];
      closeUploadModal();
      engine?.syncCollection(userItems, settings.show_samples, res.item.id);
      onNotify(`Hung "${res.item.title}" in Room ${res.item.room}.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to upload artwork.');
    } finally {
      uploadBusy = false;
    }
  }

  // ------------------------------------------------------------------
  // Edit / Delete User-Hung Artwork
  // ------------------------------------------------------------------
  function openEditModal(art: GalleryDisplayArtwork) {
    if (!art.isUser || !art.dbId) return;
    const found = userItems.find((i) => i.id === art.dbId);
    if (!found) return;
    editingItem = found;
    editTitle = found.title;
    editYear = found.year;
    editRoom = found.room;
    settingsOpen = false;
    engine?.setModalOpen(true);
  }

  function closeEditModal() {
    editingItem = null;
    engine?.setModalOpen(false);
  }

  async function saveEditedArtwork() {
    if (!editingItem || editBusy) return;
    editBusy = true;
    try {
      const res = await updateGalleryArtwork(editingItem.id, {
        title: (editTitle.trim() || editingItem.title).toUpperCase(),
        year: editYear.trim().slice(0, 4),
        room: editRoom
      });
      userItems = userItems.map((i) => (i.id === res.item.id ? res.item : i));
      closeEditModal();
      engine?.syncCollection(userItems, settings.show_samples, res.item.id);
      onNotify(`Updated "${res.item.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not update artwork.');
    } finally {
      editBusy = false;
    }
  }

  async function removeArtwork(dbId: number, title: string) {
    try {
      await deleteGalleryArtwork(dbId);
      userItems = userItems.filter((i) => i.id !== dbId);
      if (editingItem?.id === dbId) closeEditModal();
      engine?.syncCollection(userItems, settings.show_samples);
      onNotify(`Removed "${title}" from gallery.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete artwork.');
    }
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
      if (uploadOpen) {
        closeUploadModal();
      } else if (editingItem) {
        closeEditModal();
      } else if (settingsOpen) {
        settingsOpen = false;
      }
    }
  }

  // Sync automatically whenever Juno's global theme changes while `Match Juno Theme` is active
  $effect(() => {
    const t = activeJunoTheme;
    if (settings.atmosphere === 'match_theme' && engine) {
      const desiredMarble: GalleryMarbleStyle = t.scheme === 'dark' ? 'NERO' : 'CARRARA';
      if (settings.marble_style !== desiredMarble) {
        settings = { ...settings, marble_style: desiredMarble };
      }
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
    engine.setFloatingLabelEl(bulletLabelEl);

    const unregGallery = engineScheduler.registerEngine({
      id: 'gallery-3d',
      activePages: ['gallery'],
      pause: () => engine?.setPaused(true),
      resume: () => engine?.setPaused(false),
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
        settings = data.settings;
        if (settings.atmosphere === 'match_theme') {
          settings = {
            ...settings,
            marble_style: activeJunoTheme.scheme === 'dark' ? 'NERO' : 'CARRARA'
          };
        }
        onZenChange(settings.zen_mode);
        engine?.applySettings(settings, activeJunoTheme);
        engine?.setMode(settings.default_mode);
        engine?.syncCollection(userItems, settings.show_samples);
      } catch {
        if (unmounted) return;
        // Fallback to local procedural starter artworks if request fails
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
    // Strict RTX 4050 VRAM release on leaving Gallery view
    engine?.dispose();
    engine = null;
  });
</script>

<section
  class="gallery-shell"
  class:zen={settings.zen_mode}
  class:dark-surface={isDarkSurface}
  style="
    --g-bg: {isThemeMatch ? activeJunoTheme.bg : '#FAFAFA'};
    --g-ink: {isThemeMatch ? activeJunoTheme.ink : '#111111'};
    --g-muted: {isThemeMatch ? activeJunoTheme.muted : '#888888'};
    --g-accent: {isThemeMatch ? (activeJunoTheme.scheme === 'dark' ? '#ff7a3d' : activeJunoTheme.brand) : '#E30613'};
    --g-veil: {isThemeMatch ? (activeJunoTheme.scheme === 'dark' ? 'rgba(10, 14, 26, 0.92)' : 'rgba(220, 232, 245, 0.92)') : 'rgba(250, 250, 250, 0.93)'};
    --g-drop: {isThemeMatch ? (activeJunoTheme.scheme === 'dark' ? 'rgba(255, 255, 255, 0.06)' : 'rgba(16, 32, 51, 0.08)') : '#F1F1EC'};
    --g-line: {isThemeMatch ? (activeJunoTheme.scheme === 'dark' ? 'rgba(255, 255, 255, 0.2)' : 'rgba(16, 32, 51, 0.24)') : 'rgba(17, 17, 17, 0.2)'};
  "
>
  <!-- Full-Viewport Three.js Canvas Host -->
  <div class="canvas-host" bind:this={canvasHost}></div>

  <!-- Top-Left: Swiss Brand & Active Room -->
  <header class="swiss-ui top-left">
    <button
      type="button"
      class="brand-title"
      onclick={() => {
        engine?.clearFocus();
        engine?.setFilter('ALL');
      }}
    >
      JUNO GALLERY
    </button>
    <span class="room-subtitle">{roomSubtitle}</span>
  </header>

  <!-- Top-Right: Room Filters, + ADD, ZEN, & Dedicated Gallery SETTINGS -->
  <nav class="swiss-ui top-right" aria-label="Exhibition Rooms">
    <button type="button" class="ui-btn" class:active={hud.filter === 'ALL'} onclick={() => engine?.setFilter('ALL')}>
      <span>ALL</span><span class="red-dot"></span>
    </button>
    {#each ROOMS as rm}
      <button type="button" class="ui-btn" class:active={hud.filter === rm} onclick={() => engine?.setFilter(rm)}>
        <span>{rm}</span><span class="red-dot"></span>
      </button>
    {/each}
    <button type="button" class="ui-btn" onclick={openUploadModal}>
      <span>+ ADD</span><span class="red-dot"></span>
    </button>
    <button
      type="button"
      class="ui-btn"
      class:active={settings.zen_mode}
      onclick={() => applyAndSaveSettings({ zen_mode: !settings.zen_mode }, true)}
      title="Toggle Zen / Fullscreen (hides Juno side rail)"
    >
      <span>ZEN</span><span class="red-dot"></span>
    </button>
    <button
      type="button"
      class="ui-btn"
      class:active={settingsOpen}
      onclick={() => (settingsOpen = !settingsOpen)}
    >
      <span>SETTINGS</span><span class="red-dot"></span>
    </button>
  </nav>

  <!-- Bottom-Left: Mode Micro-Hint -->
  <div class="swiss-ui bottom-left" class:faded={hintFaded}>
    {MODE_HINTS[hud.mode]}
  </div>

  <!-- Bottom-Right: Five Spatial Modes -->
  <nav class="swiss-ui bottom-right" aria-label="Gallery Modes">
    {#each MODES as m}
      <button type="button" class="ui-btn" class:active={hud.mode === m} onclick={() => engine?.setMode(m)}>
        <span>{m}</span><span class="red-dot"></span>
      </button>
    {/each}
  </nav>

  <!-- 3D-Tracked Floating Swiss Bullet Label (positioned directly by GalleryEngine.ts at 60fps) -->
  <div class="bullet-label" bind:this={bulletLabelEl} aria-live="polite">
    {#if activeArtwork}
      <div class="bullet-row">
        <span class="swiss-bullet"></span>
        <span>{activeArtwork.code}</span>
        <span>{activeArtwork.title}</span>
        <span class="bullet-year">{activeArtwork.year}</span>
      </div>
      <div class="bullet-room">{settings.room_names[activeArtwork.room] || `RAUM ${activeArtwork.room}`}</div>
      {#if focusedArtwork && focusedArtwork.isUser && focusedArtwork.dbId && focusedArtwork.key === activeArtwork.key}
        <div class="bullet-actions">
          <button type="button" class="bullet-act-btn" onclick={() => openEditModal(focusedArtwork)}>EDIT</button>
          <span class="bullet-sep">·</span>
          <button
            type="button"
            class="bullet-act-btn danger"
            onclick={() => removeArtwork(focusedArtwork.dbId!, focusedArtwork.title)}
          >
            REMOVE
          </button>
        </div>
      {/if}
    {/if}
  </div>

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

  <!-- Empty State Hint if Sample Collection is hidden & no user works exist -->
  {#if hud.artworks.length === 0}
    <div class="empty-gallery">
      <div class="drop-title">
        <span class="swiss-bullet"></span>
        <span>GALLERY EMPTY</span>
      </div>
      <div class="drop-sub">DROP AN IMAGE OR CLICK + ADD TO HANG YOUR FIRST WORK</div>
    </div>
  {/if}

  <!-- Full-Screen Drag & Drop Veil -->
  <div class="drop-overlay" class:active={dragDepth > 0 && !uploadOpen} aria-hidden={dragDepth === 0}>
    <div class="drop-title">
      <span class="swiss-bullet"></span>
      <span>DROP ARTWORK TO HANG</span>
    </div>
    <div class="drop-sub">PRESERVES 2560 × 1440 · 1223 × 2700 · ANY ASPECT RATIO</div>
  </div>

  <!-- Minimalist Swiss Hang-Artwork Modal -->
  {#if uploadOpen}
    <div class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="uploadModalTitle">
      <div class="upload-sheet">
        <div class="upload-header">
          <span id="uploadModalTitle">HANG ARTWORK</span>
          <button type="button" class="action-secondary" onclick={closeUploadModal}>ESC</button>
        </div>

        <div
          class="upload-dropzone"
          class:has-image={Boolean(uploadPreviewUrl)}
          class:dragover={dragDepth > 0}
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
                <span class="swiss-bullet"></span>
                <span>DROP IMAGE OR CLICK TO BROWSE</span>
              </div>
              <div class="drop-sub">2560 × 1440 · 1223 × 2700 · PNG / JPG / WEBP</div>
            </div>
          {/if}
        </div>

        <div class="upload-meta">{uploadMeta}</div>

        <div class="upload-fields">
          <div class="field-group">
            <label class="field-label" for="artLabelInput">ARTWORK LABEL</label>
            <input
              id="artLabelInput"
              bind:this={labelInputEl}
              bind:value={uploadTitle}
              class="swiss-input"
              type="text"
              placeholder="UNTITLED STUDY"
              maxlength="48"
              autocomplete="off"
              onkeydown={(e) => {
                if (e.key === 'Enter' && uploadFile && !uploadBusy) {
                  e.preventDefault();
                  void confirmHangArtwork();
                }
              }}
            />
          </div>
          <div class="field-group">
            <label class="field-label" for="artYearInput">YEAR</label>
            <input
              id="artYearInput"
              bind:value={uploadYear}
              class="swiss-input"
              type="text"
              maxlength="4"
              autocomplete="off"
              onkeydown={(e) => {
                if (e.key === 'Enter' && uploadFile && !uploadBusy) {
                  e.preventDefault();
                  void confirmHangArtwork();
                }
              }}
            />
          </div>
        </div>

        <div class="field-group">
          <span class="field-label">ROOM</span>
          <div class="room-select-row">
            {#each ROOMS as rm}
              <button
                type="button"
                class="ui-btn"
                class:active={uploadRoom === rm}
                onclick={() => (uploadRoom = rm)}
              >
                <span>{rm}</span><span class="red-dot"></span>
              </button>
            {/each}
          </div>
        </div>

        <div class="upload-actions">
          <button type="button" class="action-secondary" onclick={closeUploadModal}>CANCEL</button>
          <button
            type="button"
            class="action-primary"
            disabled={!uploadFile || uploadBusy}
            onclick={confirmHangArtwork}
          >
            <span class="swiss-bullet"></span>
            <span>{uploadBusy ? 'HANGING…' : 'HANG WORK'}</span>
          </button>
        </div>
      </div>
    </div>
  {/if}

  <!-- Edit Hung Artwork Modal -->
  {#if editingItem}
    <div class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="editModalTitle">
      <div class="upload-sheet">
        <div class="upload-header">
          <span id="editModalTitle">EDIT ARTWORK</span>
          <button type="button" class="action-secondary" onclick={closeEditModal}>ESC</button>
        </div>

        <div class="upload-fields">
          <div class="field-group">
            <label class="field-label" for="editLabelInput">ARTWORK LABEL</label>
            <input id="editLabelInput" bind:value={editTitle} class="swiss-input" type="text" maxlength="48" />
          </div>
          <div class="field-group">
            <label class="field-label" for="editYearInput">YEAR</label>
            <input id="editYearInput" bind:value={editYear} class="swiss-input" type="text" maxlength="4" />
          </div>
        </div>

        <div class="field-group">
          <span class="field-label">ROOM</span>
          <div class="room-select-row">
            {#each ROOMS as rm}
              <button
                type="button"
                class="ui-btn"
                class:active={editRoom === rm}
                onclick={() => (editRoom = rm)}
              >
                <span>{rm}</span><span class="red-dot"></span>
              </button>
            {/each}
          </div>
        </div>

        <div class="upload-actions">
          <button
            type="button"
            class="action-secondary danger"
            onclick={() => editingItem && removeArtwork(editingItem.id, editingItem.title)}
          >
            DELETE WORK
          </button>
          <div class="edit-right-btns">
            <button type="button" class="action-secondary" onclick={closeEditModal}>CANCEL</button>
            <button type="button" class="action-primary" disabled={editBusy} onclick={saveEditedArtwork}>
              <span class="swiss-bullet"></span>
              <span>{editBusy ? 'SAVING…' : 'SAVE'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  {/if}

  <!-- Dedicated Gallery Sub-Settings Drawer (separate from Juno global Settings, persisted to data/juno.db) -->
  <aside class="settings-panel" class:open={settingsOpen} aria-label="Gallery Sub-Settings">
    <div class="settings-header">
      <span>GALLERY SETTINGS</span>
      <button type="button" class="action-secondary" onclick={() => (settingsOpen = false)}>ESC</button>
    </div>

    <!-- 1. Atmosphere & Display -->
    <div class="settings-section">
      <div class="settings-section-title">ATMOSPHERE &amp; DISPLAY</div>

      <div class="setting-row">
        <span class="setting-label">GALLERY THEME</span>
        <div class="choice-row">
          <button
            type="button"
            class="ui-btn"
            class:active={settings.atmosphere === 'swiss_white'}
            onclick={() => setAtmosphere('swiss_white')}
          >
            <span>SWISS WHITE</span><span class="red-dot"></span>
          </button>
          <button
            type="button"
            class="ui-btn"
            class:active={settings.atmosphere === 'match_theme'}
            onclick={() => setAtmosphere('match_theme')}
          >
            <span>MATCH JUNO</span><span class="red-dot"></span>
          </button>
        </div>
      </div>

      <div class="setting-row-inline">
        <span class="setting-label">ZEN / FULLSCREEN</span>
        <button
          type="button"
          class="swiss-toggle"
          class:on={settings.zen_mode}
          onclick={() => applyAndSaveSettings({ zen_mode: !settings.zen_mode }, true)}
        >
          <span class="toggle-dot"></span>
          <span>{settings.zen_mode ? 'ON' : 'OFF'}</span>
        </button>
      </div>

      <div class="setting-row-inline">
        <span class="setting-label">SHOW SAMPLE COLLECTION</span>
        <button
          type="button"
          class="swiss-toggle"
          class:on={settings.show_samples}
          onclick={() => applyAndSaveSettings({ show_samples: !settings.show_samples }, true)}
        >
          <span class="toggle-dot"></span>
          <span>{settings.show_samples ? 'ON' : 'OFF'}</span>
        </button>
      </div>
    </div>

    <!-- 2. Ray-Traced Reflection & Floor -->
    <div class="settings-section">
      <div class="settings-section-title">RAY-TRACED REFLECTION &amp; FLOOR</div>

      <div class="setting-row-inline">
        <span class="setting-label">PLANAR RAY-TRACE</span>
        <button
          type="button"
          class="swiss-toggle"
          class:on={settings.raytrace_enabled}
          onclick={() => applyAndSaveSettings({ raytrace_enabled: !settings.raytrace_enabled }, true)}
        >
          <span class="toggle-dot"></span>
          <span>{settings.raytrace_enabled ? 'ON' : 'OFF'}</span>
        </button>
      </div>

      <div class="setting-row">
        <div class="setting-row-inline">
          <span class="setting-label">REFLECTION INTENSITY</span>
          <span class="setting-value">{settings.reflect_strength}%</span>
        </div>
        <input
          class="swiss-range"
          type="range"
          min="0"
          max="100"
          step="1"
          value={settings.reflect_strength}
          oninput={(e) =>
            applyAndSaveSettings({ reflect_strength: Number((e.currentTarget as HTMLInputElement).value) })}
        />
      </div>

      <div class="setting-row">
        <div class="setting-row-inline">
          <span class="setting-label">SURFACE GLOSS BLUR</span>
          <span class="setting-value">{settings.marble_roughness}%</span>
        </div>
        <input
          class="swiss-range"
          type="range"
          min="0"
          max="100"
          step="1"
          value={settings.marble_roughness}
          oninput={(e) =>
            applyAndSaveSettings({ marble_roughness: Number((e.currentTarget as HTMLInputElement).value) })}
        />
      </div>

      <div class="setting-row-inline">
        <span class="setting-label">FLOOR SURFACE</span>
        <button
          type="button"
          class="swiss-toggle"
          class:on={settings.floor_visible}
          onclick={() => applyAndSaveSettings({ floor_visible: !settings.floor_visible }, true)}
        >
          <span class="toggle-dot"></span>
          <span>{settings.floor_visible ? 'ON' : 'OFF'}</span>
        </button>
      </div>

      <div class="setting-row">
        <span class="setting-label">MARBLE FINISH</span>
        <div class="choice-row">
          {#each (['CARRARA', 'TRAVERTINE', 'NERO'] as GalleryMarbleStyle[]) as style}
            <button
              type="button"
              class="ui-btn"
              class:active={settings.marble_style === style}
              onclick={() => applyAndSaveSettings({ marble_style: style }, true)}
            >
              <span>{style === 'TRAVERTINE' ? 'STONE' : style}</span><span class="red-dot"></span>
            </button>
          {/each}
        </div>
      </div>
    </div>

    <!-- 3. Physics & Optics -->
    <div class="settings-section">
      <div class="settings-section-title">PHYSICS &amp; OPTICS</div>

      <div class="setting-row">
        <div class="setting-row-inline">
          <span class="setting-label">FABRIC MOTION</span>
          <span class="setting-value">{settings.fabric_strength}%</span>
        </div>
        <input
          class="swiss-range"
          type="range"
          min="0"
          max="150"
          step="5"
          value={settings.fabric_strength}
          oninput={(e) =>
            applyAndSaveSettings({ fabric_strength: Number((e.currentTarget as HTMLInputElement).value) })}
        />
      </div>

      <div class="setting-row">
        <div class="setting-row-inline">
          <span class="setting-label">OPTICAL FOV</span>
          <span class="setting-value">{settings.base_fov}°</span>
        </div>
        <input
          class="swiss-range"
          type="range"
          min="36"
          max="60"
          step="1"
          value={settings.base_fov}
          oninput={(e) => applyAndSaveSettings({ base_fov: Number((e.currentTarget as HTMLInputElement).value) })}
        />
      </div>

      <div class="setting-row">
        <span class="setting-label">DEFAULT SPATIAL MODE</span>
        <div class="choice-row wrap">
          {#each MODES as m}
            <button
              type="button"
              class="ui-btn"
              class:active={settings.default_mode === m}
              onclick={() => {
                engine?.setMode(m);
                applyAndSaveSettings({ default_mode: m }, true);
              }}
            >
              <span>{m}</span><span class="red-dot"></span>
            </button>
          {/each}
        </div>
      </div>
    </div>

    <!-- 4. Rooms & Reset -->
    <div class="settings-section">
      <div class="settings-section-title">ROOMS &amp; RESET</div>
      {#each ROOMS as rm}
        <div class="field-group compact">
          <label class="field-label" for="roomName-{rm}">ROOM {rm}</label>
          <input
            id="roomName-{rm}"
            class="swiss-input small"
            type="text"
            maxlength="64"
            value={settings.room_names[rm]}
            onchange={(e) => {
              const val = (e.currentTarget as HTMLInputElement).value.trim();
              if (val) {
                applyAndSaveSettings({ room_names: { ...settings.room_names, [rm]: val } }, true);
              }
            }}
          />
        </div>
      {/each}
    </div>

    <div class="settings-footer">
      <button type="button" class="action-secondary" onclick={handleResetDefaults}>RESET GALLERY DEFAULTS</button>
      <span class="footer-tag">RT-PLANAR</span>
    </div>
  </aside>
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
    transition: left 240ms ease, background-color 300ms ease;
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

  .canvas-host:active {
    cursor: grabbing;
  }

  .swiss-ui {
    position: absolute;
    z-index: 20;
    font-size: 11px;
    font-weight: 500;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    font-variant-numeric: tabular-nums;
    pointer-events: none;
  }

  .top-left {
    top: 22px;
    left: 28px;
    display: flex;
    align-items: center;
    gap: 16px;
  }

  .brand-title {
    font-weight: 700;
    color: var(--g-ink);
    pointer-events: auto;
    letter-spacing: 0.2em;
    padding: 0;
  }

  .room-subtitle {
    color: var(--g-muted);
    font-weight: 400;
  }

  .top-right {
    top: 22px;
    right: 40px;
    display: flex;
    align-items: center;
    gap: 18px;
    pointer-events: auto;
  }

  .bottom-left {
    bottom: 22px;
    left: 28px;
    color: var(--g-muted);
    font-size: 10px;
    transition: opacity 400ms ease;
  }

  .bottom-left.faded {
    opacity: 0.34;
  }

  .bottom-right {
    bottom: 22px;
    right: 40px;
    display: flex;
    align-items: center;
    gap: 18px;
    pointer-events: auto;
  }

  .ui-btn {
    background: transparent;
    color: var(--g-muted);
    font-size: 11px;
    font-weight: 500;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    font-variant-numeric: tabular-nums;
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    gap: 5px;
    padding: 4px 2px;
    transition: color 200ms ease;
  }

  .ui-btn:hover,
  .ui-btn.active {
    color: var(--g-ink);
  }

  .red-dot {
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background-color: var(--g-accent);
    opacity: 0;
    transition: opacity 200ms ease;
  }

  .ui-btn.active .red-dot {
    opacity: 1;
  }

  /* 3D-Tracked Floating Swiss Bullet Label */
  .bullet-label {
    position: absolute;
    top: 0;
    left: 0;
    z-index: 18;
    pointer-events: none;
    opacity: 0;
    transform: translate(-50%, 0);
    transition: opacity 220ms ease;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
  }

  :global(.bullet-label.visible) {
    opacity: 1;
  }

  .bullet-row {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--g-ink);
    font-variant-numeric: tabular-nums;
  }

  .swiss-bullet {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background-color: var(--g-accent);
    flex-shrink: 0;
  }

  .bullet-year {
    color: var(--g-muted);
    font-weight: 400;
  }

  .bullet-room {
    font-size: 9px;
    font-weight: 500;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--g-muted);
  }

  .bullet-actions {
    margin-top: 4px;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    pointer-events: auto;
  }

  .bullet-act-btn {
    font-size: 9.5px;
    font-weight: 600;
    letter-spacing: 0.2em;
    color: var(--g-ink);
    padding: 2px 4px;
  }

  .bullet-act-btn:hover {
    color: var(--g-accent);
  }

  .bullet-act-btn.danger:hover {
    color: #e30613;
  }

  .bullet-sep {
    color: var(--g-muted);
    font-size: 10px;
  }

  /* Far-Right Micro-Tick Index */
  .tick-index {
    position: absolute;
    right: 14px;
    top: 50%;
    transform: translateY(-50%);
    z-index: 20;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 6px;
    max-height: 70%;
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
    transition: width 200ms ease, background-color 200ms ease;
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

  /* Drag & Drop Veil */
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
    gap: 14px;
    opacity: 0;
    pointer-events: none;
    transition: opacity 220ms ease;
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
    letter-spacing: 0.24em;
    text-transform: uppercase;
    color: var(--g-ink);
  }

  .drop-sub {
    font-size: 10px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--g-muted);
    font-variant-numeric: tabular-nums;
  }

  /* Hang & Edit Modals */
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
    padding: 24px;
  }

  .upload-sheet {
    width: 100%;
    max-width: 520px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .upload-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--g-ink);
  }

  .upload-dropzone {
    position: relative;
    width: 100%;
    min-height: 200px;
    max-height: 260px;
    background: var(--g-drop);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 10px;
    cursor: pointer;
    overflow: hidden;
    padding: 18px;
  }

  .upload-dropzone img {
    max-width: 100%;
    max-height: 220px;
    width: auto;
    height: auto;
    object-fit: contain;
    box-shadow: 0 12px 28px rgba(0, 0, 0, 0.16);
  }

  .dropzone-prompt {
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }

  .upload-meta {
    font-size: 10px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--g-muted);
    font-variant-numeric: tabular-nums;
  }

  .upload-fields {
    display: grid;
    grid-template-columns: 1fr 96px;
    gap: 20px;
  }

  .field-group {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .field-group.compact {
    gap: 4px;
  }

  .field-label {
    font-size: 9px;
    font-weight: 500;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--g-muted);
  }

  .swiss-input {
    background: transparent;
    border-bottom: 1px solid var(--g-line);
    padding: 8px 0;
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--g-ink);
    font-variant-numeric: tabular-nums;
    outline: none;
  }

  .swiss-input.small {
    padding: 5px 0;
    font-size: 10.5px;
  }

  .swiss-input:focus {
    border-bottom-color: var(--g-accent);
  }

  .room-select-row,
  .choice-row {
    display: flex;
    align-items: center;
    gap: 16px;
  }

  .choice-row.wrap {
    flex-wrap: wrap;
    gap: 12px;
  }

  .upload-actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-top: 4px;
  }

  .edit-right-btns {
    display: flex;
    align-items: center;
    gap: 18px;
  }

  .action-primary {
    color: var(--g-ink);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 6px 0;
  }

  .action-primary:disabled {
    opacity: 0.3;
    cursor: not-allowed;
  }

  .action-secondary {
    color: var(--g-muted);
    font-size: 11px;
    font-weight: 500;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    padding: 6px 0;
  }

  .action-secondary:hover {
    color: var(--g-ink);
  }

  .action-secondary.danger:hover {
    color: #e30613;
  }

  /* Dedicated Gallery Sub-Settings Drawer */
  .settings-panel {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    width: 348px;
    max-width: 92vw;
    z-index: 45;
    background: var(--g-veil);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border-left: 1px solid var(--g-line);
    padding: 24px 28px;
    display: flex;
    flex-direction: column;
    gap: 22px;
    overflow-y: auto;
    transform: translateX(100%);
    opacity: 0;
    pointer-events: none;
    transition: transform 300ms cubic-bezier(0.22, 1, 0.36, 1), opacity 220ms ease;
  }

  .settings-panel.open {
    transform: translateX(0);
    opacity: 1;
    pointer-events: auto;
  }

  .settings-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--g-ink);
  }

  .settings-section {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .settings-section-title {
    font-size: 9px;
    font-weight: 600;
    letter-spacing: 0.24em;
    text-transform: uppercase;
    color: var(--g-muted);
  }

  .setting-row {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .setting-row-inline {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }

  .setting-label {
    font-size: 10px;
    font-weight: 500;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--g-ink);
  }

  .setting-value {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.16em;
    font-variant-numeric: tabular-nums;
    color: var(--g-accent);
  }

  .swiss-toggle {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--g-muted);
    padding: 4px 0;
  }

  .swiss-toggle.on {
    color: var(--g-ink);
  }

  .toggle-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--g-line);
    transition: background-color 200ms ease;
  }

  .swiss-toggle.on .toggle-dot {
    background: var(--g-accent);
  }

  input[type='range'].swiss-range {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 2px;
    background: var(--g-line);
    outline: none;
    cursor: pointer;
  }

  input[type='range'].swiss-range::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--g-accent);
    cursor: pointer;
  }

  .settings-footer {
    margin-top: auto;
    padding-top: 12px;
    border-top: 1px solid var(--g-line);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .footer-tag {
    font-size: 9.5px;
    letter-spacing: 0.18em;
    color: var(--g-muted);
  }

  @media (max-width: 640px) {
    .room-subtitle,
    .bottom-left {
      display: none;
    }
    .top-right,
    .bottom-right {
      right: 26px;
      gap: 12px;
    }
    .upload-fields {
      grid-template-columns: 1fr;
    }
  }
</style>

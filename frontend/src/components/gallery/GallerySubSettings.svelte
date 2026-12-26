<script lang="ts">
  import type {
    GalleryAtmosphere,
    GalleryMarbleStyle,
    GalleryMidlineInches,
    GalleryRoomInfo,
    GallerySettings,
    GallerySpatialMode
  } from '../../lib/bridge';

  interface Props {
    open: boolean;
    settings: GallerySettings;
    activeMode: GallerySpatialMode;
    rooms: GalleryRoomInfo[];
    roomItemCounts: Record<string, number>;
    onClose: () => void;
    onSelectMode: (mode: GallerySpatialMode) => void;
    onUpdateSettings: (patch: Partial<GallerySettings>, immediate?: boolean) => void;
    onSelectAtmosphere: (atm: GalleryAtmosphere) => void;
    onCreateRoom: (name: string) => Promise<void>;
    onRenameRoom: (code: string, name: string) => Promise<void>;
    onRequestDeleteRoom: (room: GalleryRoomInfo) => void;
    onResetDefaults: () => void;
  }

  let {
    open,
    settings,
    activeMode,
    rooms,
    roomItemCounts,
    onClose,
    onSelectMode,
    onUpdateSettings,
    onSelectAtmosphere,
    onCreateRoom,
    onRenameRoom,
    onRequestDeleteRoom,
    onResetDefaults
  }: Props = $props();

  const MUSEUM_LAYOUTS: Array<{ id: GallerySpatialMode; label: string }> = [
    { id: 'MASP', label: 'MASP' },
    { id: 'LOUVRE', label: 'LOUVRE' },
    { id: 'ORANGERIE', label: 'ORANGERIE' },
    { id: 'BARNES', label: 'BARNES' }
  ];

  const CLASSIC_LAYOUTS: GallerySpatialMode[] = ['ORBIT', 'PINCH', 'SOLID', 'FAN', 'WARP'];

  const ATMOSPHERES: Array<{ id: GalleryAtmosphere; label: string }> = [
    { id: 'juno_theme', label: 'Match Juno Theme' },
    { id: 'swiss_white', label: 'Swiss White' },
    { id: 'museum_warm', label: 'Museum Warm' },
    { id: 'louvre_stone', label: 'Louvre Stone' },
    { id: 'dark_gallery', label: 'Dark Gallery' }
  ];

  const MIDLINES: Array<{ value: GalleryMidlineInches; label: string }> = [
    { value: 57, label: '57" Standard' },
    { value: 60, label: '60" High Ceiling' }
  ];

  let newRoomName = $state('');
  let creatingRoom = $state(false);

  async function submitNewRoom() {
    const cleaned = newRoomName.trim();
    if (!cleaned || creatingRoom) return;
    creatingRoom = true;
    try {
      await onCreateRoom(cleaned);
      newRoomName = '';
    } finally {
      creatingRoom = false;
    }
  }

  function isAtmActive(id: GalleryAtmosphere): boolean {
    if (id === 'juno_theme') {
      return settings.atmosphere === 'juno_theme' || settings.atmosphere === 'match_theme';
    }
    return settings.atmosphere === id;
  }
</script>

<aside class="settings-drawer" class:open aria-label="Gallery Sub-Settings">
  <div class="drawer-header">
    <span>GALLERY SUB-SETTINGS</span>
    <button type="button" class="close-btn" onclick={onClose} title="Close Settings (Esc)">
      <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
        <line x1="18" y1="6" x2="6" y2="18" />
        <line x1="6" y1="6" x2="18" y2="18" />
      </svg>
    </button>
  </div>

  <!-- 1. Layout Selector (4 Museum + 5 Classic) -->
  <section class="drawer-section">
    <div class="section-title">MUSEUM LAYOUTS</div>
    <div class="chip-grid">
      {#each MUSEUM_LAYOUTS as m}
        <button
          type="button"
          class="chip-btn"
          class:active={activeMode === m.id}
          onclick={() => {
            onSelectMode(m.id);
            onUpdateSettings({ default_mode: m.id }, true);
          }}
        >
          {m.label}
        </button>
      {/each}
    </div>

    <div class="section-title sub">CLASSIC MODES</div>
    <div class="chip-grid classic">
      {#each CLASSIC_LAYOUTS as m}
        <button
          type="button"
          class="chip-btn"
          class:active={activeMode === m}
          onclick={() => {
            onSelectMode(m);
            onUpdateSettings({ default_mode: m }, true);
          }}
        >
          {m}
        </button>
      {/each}
    </div>
  </section>

  <!-- 2. Atmosphere & Curatorial Midline -->
  <section class="drawer-section">
    <div class="section-title">ATMOSPHERE &amp; CURATORIAL HANG</div>

    <div class="setting-block">
      <span class="setting-label">ATMOSPHERE</span>
      <div class="chip-grid atm">
        {#each ATMOSPHERES as atm}
          <button
            type="button"
            class="chip-btn"
            class:active={isAtmActive(atm.id)}
            onclick={() => onSelectAtmosphere(atm.id)}
          >
            {atm.label}
          </button>
        {/each}
      </div>
    </div>

    <div class="setting-block">
      <span class="setting-label">EYE-LEVEL MIDLINE</span>
      <div class="chip-grid two">
        {#each MIDLINES as mid}
          <button
            type="button"
            class="chip-btn"
            class:active={settings.midline_inches === mid.value}
            onclick={() => onUpdateSettings({ midline_inches: mid.value }, true)}
          >
            {mid.label}
          </button>
        {/each}
      </div>
    </div>

    <div class="toggle-row">
      <span class="setting-label">ZEN / FULLSCREEN</span>
      <button
        type="button"
        class="toggle-pill"
        class:on={settings.zen_mode}
        onclick={() => onUpdateSettings({ zen_mode: !settings.zen_mode }, true)}
      >
        <span class="toggle-dot"></span>
        <span>{settings.zen_mode ? 'ON' : 'OFF'}</span>
      </button>
    </div>

    <div class="toggle-row">
      <span class="setting-label">SHOW SAMPLE COLLECTION</span>
      <button
        type="button"
        class="toggle-pill"
        class:on={settings.show_samples}
        onclick={() => onUpdateSettings({ show_samples: !settings.show_samples }, true)}
      >
        <span class="toggle-dot"></span>
        <span>{settings.show_samples ? 'ON' : 'OFF'}</span>
      </button>
    </div>
  </section>

  <!-- 3. Effects & Performance -->
  <section class="drawer-section">
    <div class="section-title">EFFECTS &amp; PERFORMANCE</div>

    <div class="toggle-row">
      <span class="setting-label">SKETCHY GIF PLACARD (LiS)</span>
      <button
        type="button"
        class="toggle-pill"
        class:on={settings.sketch_placard_enabled}
        onclick={() =>
          onUpdateSettings({ sketch_placard_enabled: !settings.sketch_placard_enabled }, true)}
      >
        <span class="toggle-dot"></span>
        <span>{settings.sketch_placard_enabled ? 'ON' : 'OFF'}</span>
      </button>
    </div>

    <div class="toggle-row">
      <span class="setting-label">LEVEL OF DETAIL (LOD)</span>
      <button
        type="button"
        class="toggle-pill"
        class:on={settings.lod_enabled}
        onclick={() => onUpdateSettings({ lod_enabled: !settings.lod_enabled }, true)}
      >
        <span class="toggle-dot"></span>
        <span>{settings.lod_enabled ? 'ON' : 'OFF'}</span>
      </button>
    </div>

    <div class="toggle-row">
      <span class="setting-label">FLOOR REFLECTIONS (PLANAR)</span>
      <button
        type="button"
        class="toggle-pill"
        class:on={settings.raytrace_enabled}
        onclick={() => onUpdateSettings({ raytrace_enabled: !settings.raytrace_enabled }, true)}
      >
        <span class="toggle-dot"></span>
        <span>{settings.raytrace_enabled ? 'ON' : 'OFF'}</span>
      </button>
    </div>

    {#if settings.raytrace_enabled}
      <div class="slider-block">
        <div class="toggle-row">
          <span class="setting-label">REFLECTION STRENGTH</span>
          <span class="setting-val">{settings.reflect_strength}%</span>
        </div>
        <input
          class="drawer-range"
          type="range"
          min="0"
          max="100"
          step="1"
          value={settings.reflect_strength}
          oninput={(e) =>
            onUpdateSettings({ reflect_strength: Number((e.currentTarget as HTMLInputElement).value) })}
        />
      </div>
    {/if}

    <div class="slider-block">
      <div class="toggle-row">
        <span class="setting-label">FLOOR GLOSS BLUR</span>
        <span class="setting-val">{settings.marble_roughness}%</span>
      </div>
      <input
        class="drawer-range"
        type="range"
        min="0"
        max="100"
        step="1"
        value={settings.marble_roughness}
        oninput={(e) =>
          onUpdateSettings({ marble_roughness: Number((e.currentTarget as HTMLInputElement).value) })}
      />
    </div>

    <div class="toggle-row">
      <span class="setting-label">FLOOR SURFACE</span>
      <button
        type="button"
        class="toggle-pill"
        class:on={settings.floor_visible}
        onclick={() => onUpdateSettings({ floor_visible: !settings.floor_visible }, true)}
      >
        <span class="toggle-dot"></span>
        <span>{settings.floor_visible ? 'ON' : 'OFF'}</span>
      </button>
    </div>

    <div class="setting-block">
      <span class="setting-label">MARBLE FINISH</span>
      <div class="chip-grid three">
        {#each (['CARRARA', 'TRAVERTINE', 'NERO'] as GalleryMarbleStyle[]) as style}
          <button
            type="button"
            class="chip-btn"
            class:active={settings.marble_style === style}
            onclick={() => onUpdateSettings({ marble_style: style }, true)}
          >
            {style === 'TRAVERTINE' ? 'STONE' : style}
          </button>
        {/each}
      </div>
    </div>

    <div class="slider-block">
      <div class="toggle-row">
        <span class="setting-label">FABRIC MOTION</span>
        <span class="setting-val">{settings.fabric_strength}%</span>
      </div>
      <input
        class="drawer-range"
        type="range"
        min="0"
        max="150"
        step="5"
        value={settings.fabric_strength}
        oninput={(e) =>
          onUpdateSettings({ fabric_strength: Number((e.currentTarget as HTMLInputElement).value) })}
      />
    </div>

    <div class="slider-block">
      <div class="toggle-row">
        <span class="setting-label">OPTICAL FOV</span>
        <span class="setting-val">{settings.base_fov}°</span>
      </div>
      <input
        class="drawer-range"
        type="range"
        min="36"
        max="60"
        step="1"
        value={settings.base_fov}
        oninput={(e) =>
          onUpdateSettings({ base_fov: Number((e.currentTarget as HTMLInputElement).value) })}
      />
    </div>
  </section>

  <!-- 4. Dynamic Room Manager -->
  <section class="drawer-section">
    <div class="section-title">ROOM MANAGER</div>
    <div class="room-list">
      {#each rooms as rm (rm.code)}
        <div class="room-row">
          <span class="room-code">{rm.code}</span>
          <input
            class="room-name-input"
            type="text"
            maxlength="64"
            value={rm.name}
            aria-label="Rename room {rm.code}"
            onchange={(e) => {
              const val = (e.currentTarget as HTMLInputElement).value.trim();
              if (val && val !== rm.name) {
                void onRenameRoom(rm.code, val);
              }
            }}
          />
          <span class="room-count" title="Artworks in room">{roomItemCounts[rm.code] ?? 0}</span>
          <button
            type="button"
            class="room-del-btn"
            disabled={rooms.length <= 1}
            onclick={() => onRequestDeleteRoom(rm)}
            title={rooms.length <= 1
              ? 'At least one 3D room is required'
              : 'Delete room (artworks safely move to Closet)'}
            aria-label="Delete room {rm.code}"
          >
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="3 6 5 6 21 6" />
              <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
            </svg>
          </button>
        </div>
      {/each}
    </div>

    <div class="add-room-row">
      <input
        class="room-name-input"
        type="text"
        maxlength="64"
        placeholder="New room name…"
        bind:value={newRoomName}
        onkeydown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            void submitNewRoom();
          }
        }}
      />
      <button
        type="button"
        class="add-room-btn"
        disabled={!newRoomName.trim() || creatingRoom}
        onclick={submitNewRoom}
      >
        + ADD
      </button>
    </div>
  </section>

  <div class="drawer-footer">
    <button type="button" class="reset-btn" onclick={onResetDefaults}>RESET GALLERY DEFAULTS</button>
    <span class="footer-badge">{settings.lod_enabled ? 'LOD-3' : 'LOD-OFF'}</span>
  </div>
</aside>

<style>
  .settings-drawer {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    width: 360px;
    max-width: 92vw;
    z-index: 45;
    background: var(--g-veil);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border-left: 1px solid var(--g-line);
    padding: 20px 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    overflow-y: auto;
    transform: translateX(100%);
    opacity: 0;
    pointer-events: none;
    transition: transform 280ms cubic-bezier(0.22, 1, 0.36, 1), opacity 200ms ease;
    color: var(--g-ink);
  }

  .settings-drawer.open {
    transform: translateX(0);
    opacity: 1;
    pointer-events: auto;
  }

  .drawer-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--g-ink);
  }

  .close-btn {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--g-muted);
  }

  .close-btn:hover {
    color: var(--g-ink);
    background: color-mix(in srgb, var(--g-ink) 8%, transparent);
  }

  .drawer-section {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding-top: 12px;
    border-top: 1px solid var(--g-line);
  }

  .section-title {
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--g-muted);
  }

  .section-title.sub {
    margin-top: 4px;
  }

  .setting-block,
  .slider-block {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }

  .setting-label {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.14em;
    color: var(--g-ink);
  }

  .setting-val {
    font-size: 10px;
    font-weight: 700;
    color: var(--g-accent);
    font-variant-numeric: tabular-nums;
  }

  .chip-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
  }

  .chip-grid.classic {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .chip-grid.three {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .chip-grid.two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .chip-grid.atm {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .chip-btn {
    padding: 7px 8px;
    border-radius: 8px;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--g-muted);
    background: color-mix(in srgb, var(--g-ink) 5%, transparent);
    border: 1px solid var(--g-line);
    transition: all 150ms ease;
    text-align: center;
  }

  .chip-btn:hover {
    color: var(--g-ink);
    border-color: var(--g-ink);
  }

  .chip-btn.active {
    color: var(--brand-ink);
    background: var(--brand);
    border-color: var(--brand);
  }

  .toggle-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }

  .toggle-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--g-muted);
    border: 1px solid var(--g-line);
  }

  .toggle-pill.on {
    color: var(--g-ink);
    border-color: var(--g-accent);
  }

  .toggle-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--g-line);
  }

  .toggle-pill.on .toggle-dot {
    background: var(--g-accent);
  }

  .drawer-range {
    width: 100%;
    accent-color: var(--g-accent);
    cursor: pointer;
  }

  .room-list {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }

  .room-row {
    display: grid;
    grid-template-columns: 36px 1fr auto auto;
    align-items: center;
    gap: 8px;
  }

  .room-code {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--g-accent);
    font-variant-numeric: tabular-nums;
  }

  .room-name-input {
    background: color-mix(in srgb, var(--g-ink) 5%, transparent);
    border: 1px solid var(--g-line);
    border-radius: 7px;
    padding: 5px 8px;
    font-size: 11px;
    color: var(--g-ink);
    outline: none;
    min-width: 0;
    width: 100%;
  }

  .room-name-input:focus {
    border-color: var(--g-accent);
  }

  .room-count {
    font-size: 10px;
    color: var(--g-muted);
    font-variant-numeric: tabular-nums;
    min-width: 18px;
    text-align: right;
  }

  .room-del-btn {
    width: 26px;
    height: 26px;
    border-radius: 7px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--g-muted);
  }

  .room-del-btn:hover:not(:disabled) {
    color: #e30613;
    background: rgba(227, 6, 19, 0.12);
  }

  .room-del-btn:disabled {
    opacity: 0.3;
    cursor: not-allowed;
  }

  .add-room-row {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 8px;
    margin-top: 4px;
  }

  .add-room-btn {
    padding: 6px 12px;
    border-radius: 7px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--brand-ink);
    background: var(--brand);
  }

  .add-room-btn:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  .drawer-footer {
    margin-top: auto;
    padding-top: 14px;
    border-top: 1px solid var(--g-line);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .reset-btn {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.16em;
    color: var(--g-muted);
  }

  .reset-btn:hover {
    color: var(--g-ink);
  }

  .footer-badge {
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--g-muted);
  }
</style>

<script lang="ts">
  import {
    GALLERY_CLOSET_ROOM,
    type GalleryItem,
    type GalleryRoomInfo
  } from '../../lib/bridge';

  interface Props {
    items: GalleryItem[];
    rooms: GalleryRoomInfo[];
    onUpload: (defaultRoom: string) => void;
    onEdit: (item: GalleryItem) => void;
    onDelete: (item: GalleryItem) => void;
    onInspectIn3D: (item: GalleryItem) => void;
  }

  let { items, rooms, onUpload, onEdit, onDelete, onInspectIn3D }: Props = $props();

  let activeFilter = $state<string>('ALL');
  let searchQuery = $state('');

  const roomMap = $derived.by(() => {
    const map = new Map<string, string>();
    for (const r of rooms) map.set(r.code, r.name);
    map.set(GALLERY_CLOSET_ROOM, 'Closet Storage');
    return map;
  });

  const countsByRoom = $derived.by(() => {
    const counts: Record<string, number> = { ALL: items.length, [GALLERY_CLOSET_ROOM]: 0 };
    for (const r of rooms) counts[r.code] = 0;
    for (const item of items) {
      counts[item.room] = (counts[item.room] ?? 0) + 1;
    }
    return counts;
  });

  const filteredItems = $derived.by(() => {
    const q = searchQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (activeFilter !== 'ALL' && item.room !== activeFilter) return false;
      if (!q) return true;
      const rName = (roomMap.get(item.room) || item.room).toLowerCase();
      return (
        item.title.toLowerCase().includes(q) ||
        item.year.toLowerCase().includes(q) ||
        (item.description || '').toLowerCase().includes(q) ||
        item.room.toLowerCase().includes(q) ||
        rName.includes(q)
      );
    });
  });

  function formatRoomBadge(code: string): string {
    if (code === GALLERY_CLOSET_ROOM) return 'CLOSET';
    return `ROOM ${code}`;
  }
</script>

<div class="closet-shell">
  <div class="closet-toolbar">
    <div class="filter-pills" role="tablist" aria-label="Filter collection by room">
      <button
        type="button"
        class="pill"
        class:active={activeFilter === 'ALL'}
        onclick={() => (activeFilter = 'ALL')}
      >
        <span>All</span>
        <span class="pill-count">{countsByRoom.ALL ?? 0}</span>
      </button>

      <button
        type="button"
        class="pill"
        class:active={activeFilter === GALLERY_CLOSET_ROOM}
        onclick={() => (activeFilter = GALLERY_CLOSET_ROOM)}
      >
        <span>Closet</span>
        <span class="pill-count">{countsByRoom[GALLERY_CLOSET_ROOM] ?? 0}</span>
      </button>

      {#each rooms as rm (rm.code)}
        <button
          type="button"
          class="pill"
          class:active={activeFilter === rm.code}
          onclick={() => (activeFilter = rm.code)}
          title={rm.name}
        >
          <span>{rm.code}</span>
          <span class="pill-count">{countsByRoom[rm.code] ?? 0}</span>
        </button>
      {/each}
    </div>

    <div class="closet-actions">
      <div class="search-box">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="11" cy="11" r="8" />
          <line x1="21" y1="21" x2="16.65" y2="16.65" />
        </svg>
        <input
          type="search"
          bind:value={searchQuery}
          placeholder="Search artworks, years, notes…"
          aria-label="Search artworks"
        />
      </div>

      <button
        type="button"
        class="upload-pill"
        onclick={() => onUpload(activeFilter === 'ALL' ? GALLERY_CLOSET_ROOM : activeFilter)}
        title="Upload artwork"
      >
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="12" y1="5" x2="12" y2="19" />
          <line x1="5" y1="12" x2="19" y2="12" />
        </svg>
        <span>Add Work</span>
      </button>
    </div>
  </div>

  {#if filteredItems.length === 0}
    <div class="closet-empty">
      <div class="empty-title">
        {items.length === 0 ? 'Your Closet & Collection is empty' : 'No matching artworks'}
      </div>
      <div class="empty-sub">
        {items.length === 0
          ? 'Upload images to store them in the 2D Closet (0% 3D GPU) or hang them in any 3D room.'
          : 'Try clearing the search query or switching room filters.'}
      </div>
    </div>
  {:else}
    <div class="masonry-grid">
      {#each filteredItems as item (item.id)}
        <article class="masonry-card">
          <div class="card-media">
            <img
              src={item.url}
              alt={item.title}
              width={item.width}
              height={item.height}
              loading="lazy"
              decoding="async"
            />
            <span class="room-tag" class:is-closet={item.room === GALLERY_CLOSET_ROOM}>
              {formatRoomBadge(item.room)}
            </span>

            <div class="card-hover-bar">
              {#if item.room !== GALLERY_CLOSET_ROOM}
                <button
                  type="button"
                  class="card-icon-btn"
                  onclick={() => onInspectIn3D(item)}
                  title="View in 3D Gallery"
                  aria-label="View in 3D Gallery"
                >
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                    <circle cx="12" cy="12" r="3" />
                  </svg>
                </button>
              {/if}
              <button
                type="button"
                class="card-icon-btn"
                onclick={() => onEdit(item)}
                title="Edit & Move placement"
                aria-label="Edit artwork"
              >
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M12 20h9" />
                  <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z" />
                </svg>
              </button>
              <button
                type="button"
                class="card-icon-btn danger"
                onclick={() => onDelete(item)}
                title="Delete artwork"
                aria-label="Delete artwork"
              >
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                </svg>
              </button>
            </div>
          </div>

          <div class="card-body">
            <div class="card-title-row">
              <span class="card-title">{item.title}</span>
              {#if item.year}
                <span class="card-year">{item.year}</span>
              {/if}
            </div>
            <div class="card-dims">{item.width} × {item.height} px</div>
            {#if item.description}
              <p class="card-desc">{item.description}</p>
            {/if}
          </div>
        </article>
      {/each}
    </div>
  {/if}
</div>

<style>
  .closet-shell {
    position: absolute;
    inset: 0;
    z-index: 16;
    background: var(--bg);
    color: var(--ink);
    padding: 70px 28px 28px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 18px;
  }

  .closet-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--g-line);
  }

  .filter-pills {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }

  .pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
    background: color-mix(in srgb, var(--panel) 65%, transparent);
    border: 1px solid color-mix(in srgb, var(--line) 65%, transparent);
    transition: all 160ms ease;
  }

  .pill:hover {
    color: var(--ink);
    border-color: var(--line);
  }

  .pill.active {
    color: var(--brand-ink);
    background: var(--brand);
    border-color: var(--brand);
  }

  .pill-count {
    font-size: 10px;
    opacity: 0.8;
    font-variant-numeric: tabular-nums;
  }

  .closet-actions {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .search-box {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--panel) 72%, transparent);
    border: 1px solid color-mix(in srgb, var(--line) 70%, transparent);
    color: var(--muted);
    min-width: 220px;
  }

  .search-box input {
    background: transparent;
    border: none;
    outline: none;
    color: var(--ink);
    font-size: 12px;
    width: 100%;
  }

  .search-box input::placeholder {
    color: var(--muted);
  }

  .upload-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 7px 14px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--brand-ink);
    background: var(--brand);
    transition: filter 160ms ease;
  }

  .upload-pill:hover {
    filter: brightness(1.08);
  }

  .closet-empty {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    text-align: center;
    padding: 48px 16px;
  }

  .empty-title {
    font-size: 14px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--ink);
  }

  .empty-sub {
    font-size: 12.5px;
    color: var(--muted);
    max-width: 420px;
  }

  /* Pinterest-style natural-aspect-ratio masonry */
  .masonry-grid {
    columns: 4 240px;
    column-gap: 16px;
  }

  .masonry-card {
    break-inside: avoid;
    margin-bottom: 16px;
    border-radius: 12px;
    overflow: hidden;
    background: color-mix(in srgb, var(--panel) 82%, transparent);
    border: 1px solid color-mix(in srgb, var(--line) 60%, transparent);
    display: flex;
    flex-direction: column;
    transition: transform 180ms ease, border-color 180ms ease;
  }

  .masonry-card:hover {
    transform: translateY(-2px);
    border-color: var(--accent);
  }

  .card-media {
    position: relative;
    width: 100%;
    background: rgba(0, 0, 0, 0.12);
  }

  .card-media img {
    display: block;
    width: 100%;
    height: auto;
  }

  .room-tag {
    position: absolute;
    top: 8px;
    left: 8px;
    padding: 3px 8px;
    border-radius: 999px;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    background: rgba(10, 12, 16, 0.72);
    color: #f4f5f7;
    backdrop-filter: blur(8px);
  }

  .room-tag.is-closet {
    background: rgba(24, 24, 28, 0.84);
    border: 1px solid rgba(255, 255, 255, 0.18);
  }

  .card-hover-bar {
    position: absolute;
    top: 8px;
    right: 8px;
    display: flex;
    align-items: center;
    gap: 5px;
    opacity: 0;
    transition: opacity 160ms ease;
  }

  .masonry-card:hover .card-hover-bar,
  .masonry-card:focus-within .card-hover-bar {
    opacity: 1;
  }

  .card-icon-btn {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: rgba(10, 12, 16, 0.76);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.16);
    backdrop-filter: blur(8px);
  }

  .card-icon-btn:hover {
    background: rgba(10, 12, 16, 0.94);
  }

  .card-icon-btn.danger:hover {
    background: rgba(200, 20, 30, 0.88);
  }

  .card-body {
    padding: 10px 12px 12px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .card-title-row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px;
  }

  .card-title {
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink);
    word-break: break-word;
  }

  .card-year {
    font-size: 10.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    flex-shrink: 0;
  }

  .card-dims {
    font-size: 10px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }

  .card-desc {
    margin: 4px 0 0;
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--muted);
    display: -webkit-box;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
</style>

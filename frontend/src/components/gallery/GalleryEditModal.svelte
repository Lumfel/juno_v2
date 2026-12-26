<script lang="ts">
  import {
    GALLERY_CLOSET_ROOM,
    type GalleryItem,
    type GalleryRoomInfo
  } from '../../lib/bridge';

  interface Props {
    item: GalleryItem;
    rooms: GalleryRoomInfo[];
    busy: boolean;
    onSaveDetails: (payload: { title: string; year: string; description: string }) => void;
    onRequestMove: (targetRoom: string, targetLabel: string) => void;
    onRequestDelete: () => void;
    onClose: () => void;
  }

  let { item, rooms, busy, onSaveDetails, onRequestMove, onRequestDelete, onClose }: Props = $props();

  let title = $state('');
  let year = $state('');
  let description = $state('');
  let selectedRoom = $state('');

  $effect(() => {
    title = item.title;
    year = item.year;
    description = item.description || '';
    const defaultTarget =
      item.room !== GALLERY_CLOSET_ROOM && rooms.some((r) => r.code === item.room)
        ? item.room
        : rooms[0]?.code ?? '01';
    selectedRoom = defaultTarget;
  });

  const currentLocationLabel = $derived.by(() => {
    if (item.room === GALLERY_CLOSET_ROOM) return 'Closet (2D Storage)';
    const found = rooms.find((r) => r.code === item.room);
    return found ? `Room ${found.code} — ${found.name}` : `Room ${item.room}`;
  });

  const selectedRoomLabel = $derived.by(() => {
    const found = rooms.find((r) => r.code === selectedRoom);
    return found ? `Room ${found.code} (${found.name})` : `Room ${selectedRoom}`;
  });

  const canMoveToRoom = $derived(Boolean(selectedRoom) && selectedRoom !== item.room);
  const canMoveToCloset = $derived(item.room !== GALLERY_CLOSET_ROOM);

  function handleSave() {
    onSaveDetails({
      title: (title.trim() || item.title).toUpperCase(),
      year: year.trim().slice(0, 8),
      description: description.trim()
    });
  }
</script>

<div class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="editArtModalTitle">
  <div class="edit-sheet">
    <div class="sheet-header">
      <span id="editArtModalTitle">EDIT LABEL &amp; DESCRIPTION</span>
      <button type="button" class="text-btn" onclick={onClose}>ESC</button>
    </div>

    <div class="fields-row">
      <div class="field-group">
        <label class="field-label" for="editTitleInput">TITLE</label>
        <input id="editTitleInput" class="glass-input" type="text" maxlength="64" bind:value={title} />
      </div>
      <div class="field-group">
        <label class="field-label" for="editYearInput">YEAR</label>
        <input id="editYearInput" class="glass-input" type="text" maxlength="8" bind:value={year} />
      </div>
    </div>

    <div class="field-group">
      <label class="field-label" for="editDescInput">DESCRIPTION / CURATORIAL NOTE</label>
      <textarea
        id="editDescInput"
        class="glass-textarea"
        rows="4"
        maxlength="2000"
        placeholder="Add medium, provenance, or personal notes…"
        bind:value={description}
      ></textarea>
    </div>

    <!-- Separate Move Placement Section with Room Dropdown + Two Dedicated Buttons -->
    <div class="move-box">
      <div class="move-head">
        <span class="field-label">MOVE PLACEMENT</span>
        <span class="current-loc">Current: {currentLocationLabel}</span>
      </div>

      <div class="move-controls">
        <select
          class="room-select"
          bind:value={selectedRoom}
          aria-label="Destination 3D Room"
        >
          {#each rooms as rm (rm.code)}
            <option value={rm.code}>Room {rm.code} · {rm.name}</option>
          {/each}
        </select>

        <div class="move-btn-row">
          <button
            type="button"
            class="move-btn primary"
            disabled={!canMoveToRoom || busy}
            onclick={() => onRequestMove(selectedRoom, selectedRoomLabel)}
          >
            Move to Room
          </button>

          <button
            type="button"
            class="move-btn closet"
            disabled={!canMoveToCloset || busy}
            onclick={() => onRequestMove(GALLERY_CLOSET_ROOM, 'Closet (2D Storage)')}
          >
            Move to Closet
          </button>
        </div>
      </div>
    </div>

    <div class="sheet-actions">
      <button type="button" class="text-btn danger" disabled={busy} onclick={onRequestDelete}>
        DELETE WORK
      </button>
      <div class="right-actions">
        <button type="button" class="text-btn" disabled={busy} onclick={onClose}>CANCEL</button>
        <button type="button" class="save-btn" disabled={busy} onclick={handleSave}>
          {busy ? 'SAVING…' : 'SAVE DETAILS'}
        </button>
      </div>
    </div>
  </div>
</div>

<style>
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

  .edit-sheet {
    width: 100%;
    max-width: 540px;
    background: color-mix(in srgb, var(--panel) 90%, transparent);
    border: 1px solid var(--g-line);
    border-radius: 16px;
    padding: 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    color: var(--g-ink);
    box-shadow: 0 22px 48px rgba(0, 0, 0, 0.28);
  }

  .sheet-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.2em;
  }

  .fields-row {
    display: grid;
    grid-template-columns: 1fr 104px;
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
  .room-select {
    background: color-mix(in srgb, var(--bg) 70%, transparent);
    border: 1px solid var(--g-line);
    border-radius: 9px;
    padding: 9px 11px;
    font-size: 12.5px;
    color: var(--g-ink);
    outline: none;
    font-family: inherit;
  }

  .glass-textarea {
    resize: vertical;
    line-height: 1.45;
  }

  .glass-input:focus,
  .glass-textarea:focus,
  .room-select:focus {
    border-color: var(--g-accent);
  }

  .move-box {
    border: 1px solid var(--g-line);
    border-radius: 12px;
    padding: 12px 14px;
    background: color-mix(in srgb, var(--bg) 45%, transparent);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .move-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
  }

  .current-loc {
    font-size: 11px;
    font-weight: 600;
    color: var(--g-ink);
  }

  .move-controls {
    display: flex;
    flex-direction: column;
    gap: 9px;
  }

  .room-select {
    width: 100%;
    cursor: pointer;
  }

  .move-btn-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }

  .move-btn {
    padding: 8px 12px;
    border-radius: 9px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    transition: all 150ms ease;
  }

  .move-btn.primary {
    background: var(--brand);
    color: var(--brand-ink);
  }

  .move-btn.closet {
    background: color-mix(in srgb, var(--g-ink) 10%, transparent);
    color: var(--g-ink);
    border: 1px solid var(--g-line);
  }

  .move-btn:hover:not(:disabled) {
    filter: brightness(1.08);
  }

  .move-btn:disabled {
    opacity: 0.36;
    cursor: not-allowed;
  }

  .sheet-actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 6px;
  }

  .right-actions {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .text-btn {
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.16em;
    color: var(--g-muted);
    padding: 6px 4px;
  }

  .text-btn:hover:not(:disabled) {
    color: var(--g-ink);
  }

  .text-btn.danger:hover:not(:disabled) {
    color: #e30613;
  }

  .save-btn {
    padding: 8px 16px;
    border-radius: 9px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--brand-ink);
    background: var(--brand);
  }

  .save-btn:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
</style>

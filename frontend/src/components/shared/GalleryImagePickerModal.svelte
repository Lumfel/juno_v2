<script lang="ts">
  import type { GalleryItem } from '../../lib/bridge';

  interface Props {
    open: boolean;
    items: GalleryItem[];
    subtitle?: string;
    onSelect: (item: GalleryItem) => void;
    onClose: () => void;
  }

  let {
    open,
    items,
    subtitle = 'Select any local artwork from gallery/',
    onSelect,
    onClose
  }: Props = $props();
</script>

{#if open}
  <div class="modal-backdrop no-print" role="presentation" onclick={onClose}>
    <div
      class="modal-card aerogel-rain"
      role="dialog"
      aria-modal="true"
      tabindex="-1"
      aria-label="Insert from Juno Gallery"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.key === 'Escape' && onClose()}
    >
      <div class="modal-head hairline-b">
        <div>
          <h3 class="modal-title font-juno-serif">Insert from Juno Gallery</h3>
          <p class="modal-sub">{subtitle}</p>
        </div>
        <button type="button" class="close-x inner-fill" onclick={onClose} aria-label="Close gallery picker">×</button>
      </div>
      {#if items.length === 0}
        <p class="modal-empty">No uploaded artworks in gallery/ yet. Upload an image or hang pieces in Juno Gallery.</p>
      {:else}
        <div class="gal-grid">
          {#each items as item (item.id)}
            <button type="button" class="gal-card inner-fill" onclick={() => onSelect(item)}>
              <img src={item.url} alt={item.title} class="gal-thumb" />
              <span class="gal-name">{item.title || item.filename}</span>
            </button>
          {/each}
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 160;
    background: var(--modal-backdrop, rgba(8, 12, 22, 0.62));
    backdrop-filter: blur(6px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .modal-card {
    width: min(640px, 94vw);
    max-height: 82vh;
    border-radius: 20px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.96));
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .modal-head {
    padding: 14px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .modal-title {
    margin: 0;
    font-size: 16px;
    color: var(--ink);
  }
  .modal-sub {
    margin: 2px 0 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .close-x {
    width: 28px;
    height: 28px;
    border-radius: 9px;
    font-size: 16px;
    color: var(--ink);
  }
  .modal-empty {
    padding: 24px 18px;
    margin: 0;
    font-size: 12.5px;
    color: var(--muted);
  }
  .gal-grid {
    padding: 14px 18px 18px;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(136px, 1fr));
    gap: 10px;
    overflow-y: auto;
  }
  .gal-card {
    border-radius: 12px;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    text-align: left;
    color: var(--ink);
  }
  .gal-thumb {
    width: 100%;
    height: 92px;
    object-fit: cover;
    border-radius: 8px;
  }
  .gal-name {
    font-size: 11.5px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
</style>

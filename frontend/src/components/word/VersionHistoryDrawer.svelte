<script lang="ts">
  import type { DocumentVersion } from '../../lib/bridge';

  interface Props {
    open: boolean;
    versions: DocumentVersion[];
    onSaveCheckpoint: () => void;
    onRestore: (v: DocumentVersion) => void;
    onClose: () => void;
  }

  let { open, versions, onSaveCheckpoint, onRestore, onClose }: Props = $props();
</script>

{#if open}
  <div class="ver-drawer hairline-b no-print">
    <div class="ver-head">
      <div class="ver-left">
        <strong>Version History</strong>
        <button type="button" class="ver-btn inner-fill" onclick={onSaveCheckpoint}>+ Checkpoint</button>
      </div>
      <button type="button" class="ver-btn inner-fill" onclick={onClose} aria-label="Close version history">×</button>
    </div>

    {#if versions.length === 0}
      <p class="ver-empty">No checkpoints yet.</p>
    {:else}
      <div class="ver-list">
        {#each versions as v (v.id)}
          <div class="ver-row inner-fill">
            <div class="ver-info">
              <span class="ver-lbl">{v.label}</span>
              <span class="ver-meta">{v.word_count} words · {v.created_at.replace('T', ' ').slice(0, 16)}</span>
            </div>
            <button type="button" class="ver-btn inner-fill" onclick={() => onRestore(v)}>Restore</button>
          </div>
        {/each}
      </div>
    {/if}
  </div>
{/if}

<style>
  .ver-drawer {
    padding: 8px 14px;
    background: rgba(var(--bg-rgb), 0.22);
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 210px;
    overflow-y: auto;
  }
  .ver-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 12.5px;
  }
  .ver-left {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .ver-btn {
    padding: 4px 9px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .ver-empty {
    margin: 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .ver-list {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .ver-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 5px 10px;
    border-radius: 9px;
    gap: 10px;
  }
  .ver-info {
    display: flex;
    flex-direction: column;
  }
  .ver-lbl {
    font-size: 12px;
    font-weight: 600;
    color: var(--ink);
  }
  .ver-meta {
    font-size: 10.5px;
    color: var(--muted);
  }
</style>

<script lang="ts">
  import { portal } from '../../lib/portal';
  import type { SlideCustomShow, SlideData } from '../../lib/bridge';

  interface Props {
    open: boolean;
    slides: SlideData[];
    customShows: SlideCustomShow[];
    onSaveShows: (next: SlideCustomShow[]) => void;
    onPresentShow: (show: SlideCustomShow, presenterMode: boolean) => void;
    onClose: () => void;
  }

  let { open, slides, customShows, onSaveShows, onPresentShow, onClose }: Props = $props();

  let editingId = $state<string | null>(null);
  let draftName = $state('');
  let draftSlideIds = $state<string[]>([]);

  function startNewShow() {
    editingId = `show_${Date.now().toString(36)}`;
    draftName = `Custom Show ${customShows.length + 1}`;
    draftSlideIds = slides.slice(0, Math.min(5, slides.length)).map((s) => s.id);
  }

  function editShow(sh: SlideCustomShow) {
    editingId = sh.id;
    draftName = sh.name;
    const valid = new Set(slides.map((s) => s.id));
    draftSlideIds = sh.slideIds.filter((id) => valid.has(id));
  }

  function toggleSlide(id: string) {
    if (draftSlideIds.includes(id)) {
      draftSlideIds = draftSlideIds.filter((x) => x !== id);
    } else {
      draftSlideIds = [...draftSlideIds, id];
    }
  }

  function moveIncluded(idx: number, delta: number) {
    const nextIdx = idx + delta;
    if (nextIdx < 0 || nextIdx >= draftSlideIds.length) return;
    const copy = [...draftSlideIds];
    const [item] = copy.splice(idx, 1);
    copy.splice(nextIdx, 0, item);
    draftSlideIds = copy;
  }

  function saveDraft() {
    if (!editingId) return;
    const cleanName = draftName.trim() || 'Custom Show';
    if (draftSlideIds.length === 0) return;
    const exists = customShows.some((s) => s.id === editingId);
    const updated: SlideCustomShow = {
      id: editingId,
      name: cleanName,
      slideIds: [...draftSlideIds]
    };
    const next = exists
      ? customShows.map((s) => (s.id === editingId ? updated : s))
      : [...customShows, updated];
    onSaveShows(next);
    editingId = null;
  }

  function deleteShow(id: string) {
    onSaveShows(customShows.filter((s) => s.id !== id));
    if (editingId === id) editingId = null;
  }

  function slideLabel(id: string): string {
    const idx = slides.findIndex((s) => s.id === id);
    if (idx < 0) return 'Slide';
    const sl = slides[idx];
    const h = (sl.heading || '').trim() || `Slide ${idx + 1}`;
    return `${idx + 1}. ${h.slice(0, 34)}`;
  }
</script>

{#if open}
  <div use:portal class="cs-portal no-print">
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="cs-backdrop" onclick={onClose}>
      <div
        class="cs-modal aerogel-rain"
        role="dialog"
        tabindex="-1"
        aria-label="Custom Slide Shows"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => e.key === 'Escape' && onClose()}
      >
        <div class="cs-head hairline-b">
          <div>
            <strong>Custom Slide Shows</strong>
            <small>Create named subsets (e.g., “5-Min Pitch”) and present only those slides</small>
          </div>
          <button type="button" class="cs-btn inner-fill" onclick={onClose}>×</button>
        </div>

        <div class="cs-body">
          {#if editingId === null}
            <div class="cs-top-row">
              <button type="button" class="orange-pop-cta cs-cta" onclick={startNewShow}>+ New Custom Show</button>
            </div>
            {#if customShows.length === 0}
              <div class="cs-empty">
                No custom shows yet. Click <strong>+ New Custom Show</strong> to build a tailored subset of slides.
              </div>
            {:else}
              <div class="cs-list">
                {#each customShows as sh (sh.id)}
                  <div class="cs-item inner-fill">
                    <div class="cs-item-meta">
                      <strong>{sh.name}</strong>
                      <small>{sh.slideIds.length} slide{sh.slideIds.length === 1 ? '' : 's'}</small>
                    </div>
                    <div class="cs-item-acts">
                      <button type="button" class="orange-pop-cta cs-sm" onclick={() => onPresentShow(sh, false)}>▶ Present</button>
                      <button type="button" class="cs-btn inner-fill" onclick={() => onPresentShow(sh, true)}>◧ Presenter</button>
                      <button type="button" class="cs-btn inner-fill" onclick={() => editShow(sh)}>Edit</button>
                      <button type="button" class="cs-btn del inner-fill" onclick={() => deleteShow(sh.id)}>×</button>
                    </div>
                  </div>
                {/each}
              </div>
            {/if}
          {:else}
            <div class="cs-editor">
              <label class="cs-field">
                <span>Show Name</span>
                <input type="text" class="cs-inp inner-fill" bind:value={draftName} placeholder="e.g., 5-Min Pitch" />
              </label>

              <div class="cs-cols">
                <div class="cs-col">
                  <div class="cs-col-h">All Deck Slides (click to include)</div>
                  <div class="cs-scroll">
                    {#each slides as sl, idx (sl.id)}
                      {@const checked = draftSlideIds.includes(sl.id)}
                      <label class="cs-chk-row" class:checked>
                        <input type="checkbox" {checked} onchange={() => toggleSlide(sl.id)} />
                        <span>{idx + 1}. {(sl.heading || `Slide ${idx + 1}`).slice(0, 34)}</span>
                      </label>
                    {/each}
                  </div>
                </div>

                <div class="cs-col">
                  <div class="cs-col-h">Show Order ({draftSlideIds.length})</div>
                  <div class="cs-scroll">
                    {#if draftSlideIds.length === 0}
                      <div class="cs-empty-sm">Select at least one slide on the left.</div>
                    {:else}
                      {#each draftSlideIds as sid, idx (sid)}
                        <div class="cs-ord-row inner-fill">
                          <span>{slideLabel(sid)}</span>
                          <div class="cs-ord-btns">
                            <button type="button" class="cs-mini" disabled={idx === 0} onclick={() => moveIncluded(idx, -1)}>↑</button>
                            <button type="button" class="cs-mini" disabled={idx === draftSlideIds.length - 1} onclick={() => moveIncluded(idx, 1)}>↓</button>
                            <button type="button" class="cs-mini del" onclick={() => toggleSlide(sid)}>×</button>
                          </div>
                        </div>
                      {/each}
                    {/if}
                  </div>
                </div>
              </div>

              <div class="cs-foot hairline-t">
                <button type="button" class="cs-btn inner-fill" onclick={() => (editingId = null)}>Cancel</button>
                <button
                  type="button"
                  class="orange-pop-cta cs-cta"
                  disabled={draftSlideIds.length === 0}
                  onclick={saveDraft}
                >
                  Save Custom Show
                </button>
              </div>
            </div>
          {/if}
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .cs-portal {
    position: fixed;
    inset: 0;
    z-index: 9400;
  }
  .cs-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(5, 8, 18, 0.62);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .cs-modal {
    width: min(640px, 94vw);
    max-height: 82vh;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    color: var(--ink);
  }
  .cs-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
  }
  .cs-head strong {
    display: block;
    font-size: 14px;
  }
  .cs-head small {
    font-size: 11px;
    color: var(--muted);
  }
  .cs-body {
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow-y: auto;
  }
  .cs-top-row {
    display: flex;
    justify-content: flex-end;
  }
  .cs-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .cs-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 12px;
    border-radius: 10px;
  }
  .cs-item-meta strong {
    display: block;
    font-size: 13px;
  }
  .cs-item-meta small {
    font-size: 11px;
    color: var(--muted);
  }
  .cs-item-acts {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .cs-empty,
  .cs-empty-sm {
    padding: 18px;
    text-align: center;
    font-size: 12px;
    color: var(--muted);
  }
  .cs-editor {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .cs-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .cs-inp {
    padding: 7px 10px;
    border-radius: 8px;
    font-size: 13px;
    color: var(--ink);
  }
  .cs-cols {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  .cs-col {
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-width: 0;
  }
  .cs-col-h {
    font-size: 11px;
    font-weight: 700;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }
  .cs-scroll {
    max-height: 240px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding-right: 4px;
  }
  .cs-chk-row {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 8px;
    border-radius: 7px;
    font-size: 12px;
    cursor: pointer;
    background: rgba(var(--bg-rgb), 0.22);
  }
  .cs-chk-row.checked {
    background: rgba(var(--brand-rgb, 255, 122, 61), 0.16);
  }
  .cs-ord-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 8px;
    border-radius: 7px;
    font-size: 12px;
  }
  .cs-ord-btns {
    display: flex;
    gap: 3px;
  }
  .cs-mini {
    width: 20px;
    height: 20px;
    border-radius: 4px;
    font-size: 10.5px;
    color: var(--ink);
  }
  .cs-mini.del,
  .cs-btn.del {
    color: #fb7185;
  }
  .cs-foot {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    padding-top: 10px;
  }
  .cs-btn {
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .cs-cta {
    padding: 6px 14px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 700;
  }
  .cs-sm {
    padding: 4px 10px;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 700;
  }
</style>

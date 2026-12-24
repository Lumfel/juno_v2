<script lang="ts">
  export interface OutlineChapterBlock {
    id: string;
    level: number; // 0 = untitled lead, 1 = H1, 2 = H2, 3 = H3
    headingText: string;
    headingHtml: string;
    bodyHtmlList: string[];
    wordCount: number;
    collapsed: boolean;
  }

  interface Props {
    blocks: OutlineChapterBlock[];
    onReorder: (nextBlocks: OutlineChapterBlock[]) => void;
    onChangeLevel: (id: string, delta: -1 | 1) => void;
    onJumpHeading: (headingText: string) => void;
    onClose: () => void;
  }

  let { blocks, onReorder, onChangeLevel, onJumpHeading, onClose }: Props = $props();

  let collapsedIds = $state<Record<string, boolean>>({});
  let dragIdx = $state<number | null>(null);
  let overIdx = $state<number | null>(null);

  function toggleCollapse(id: string) {
    collapsedIds = { ...collapsedIds, [id]: !collapsedIds[id] };
  }

  function setAllCollapsed(flag: boolean) {
    const next: Record<string, boolean> = {};
    for (const b of blocks) next[b.id] = flag;
    collapsedIds = next;
  }

  function moveChapter(fromIdx: number, toIdx: number) {
    if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || toIdx >= blocks.length) return;
    const copy = [...blocks];
    const [moved] = copy.splice(fromIdx, 1);
    copy.splice(toIdx, 0, moved);
    onReorder(copy);
  }

  function stripText(html: string): string {
    return html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  }
</script>

<div class="outline-studio aerogel-rain no-print">
  <div class="ol-head hairline-b">
    <div class="ol-title">
      <strong class="font-juno-serif">Outline View</strong>
      <small>Collapse/expand H1–H3 sections &amp; drag-reorder whole chapters with their body paragraphs</small>
    </div>
    <div class="ol-acts">
      <button type="button" class="ol-btn inner-fill" onclick={() => setAllCollapsed(true)}>Collapse All</button>
      <button type="button" class="ol-btn inner-fill" onclick={() => setAllCollapsed(false)}>Expand All</button>
      <button type="button" class="orange-pop-cta ol-cta" onclick={onClose}>Back to Print Layout</button>
    </div>
  </div>

  <div class="ol-list">
    {#if blocks.length === 0}
      <div class="ol-empty">Add Heading 1, 2, or 3 titles to organize chapters in Outline View.</div>
    {:else}
      {#each blocks as blk, idx (blk.id)}
        {@const isCollapsed = Boolean(collapsedIds[blk.id])}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div
          class="ol-card lvl-{blk.level}"
          class:drag-over={overIdx === idx && dragIdx !== idx}
          draggable="true"
          ondragstart={(e) => {
            dragIdx = idx;
            e.dataTransfer?.setData('text/plain', blk.id);
          }}
          ondragover={(e) => {
            e.preventDefault();
            overIdx = idx;
          }}
          ondragleave={() => {
            if (overIdx === idx) overIdx = null;
          }}
          ondrop={(e) => {
            e.preventDefault();
            if (dragIdx !== null) moveChapter(dragIdx, idx);
            dragIdx = null;
            overIdx = null;
          }}
          ondragend={() => {
            dragIdx = null;
            overIdx = null;
          }}
        >
          <div class="ol-row">
            <span class="ol-grip" title="Drag whole section with its paragraphs">⋮⋮</span>
            <button
              type="button"
              class="ol-chev"
              onclick={() => toggleCollapse(blk.id)}
              title={isCollapsed ? 'Expand section' : 'Collapse section'}
            >{isCollapsed ? '▸' : '▾'}</button>
            <span class="ol-badge">
              {blk.level > 0 ? `H${blk.level}` : 'Intro'}
            </span>
            <button
              type="button"
              class="ol-heading-btn"
              onclick={() => {
                onClose();
                onJumpHeading(blk.headingText);
              }}
              title="Jump to this heading in Print Layout"
            >
              {blk.headingText || 'Document Preamble'}
            </button>
            <span class="ol-meta">{blk.bodyHtmlList.length} block{blk.bodyHtmlList.length === 1 ? '' : 's'} · {blk.wordCount}w</span>
            <div class="ol-mini-grp">
              {#if blk.level > 0}
                <button
                  type="button"
                  class="ol-mini inner-fill"
                  disabled={blk.level <= 1}
                  onclick={() => onChangeLevel(blk.id, -1)}
                  title="Promote heading level"
                >←</button>
                <button
                  type="button"
                  class="ol-mini inner-fill"
                  disabled={blk.level >= 3}
                  onclick={() => onChangeLevel(blk.id, 1)}
                  title="Demote heading level"
                >→</button>
              {/if}
              <button
                type="button"
                class="ol-mini inner-fill"
                disabled={idx === 0}
                onclick={() => moveChapter(idx, idx - 1)}
                title="Move chapter up"
              >↑</button>
              <button
                type="button"
                class="ol-mini inner-fill"
                disabled={idx === blocks.length - 1}
                onclick={() => moveChapter(idx, idx + 1)}
                title="Move chapter down"
              >↓</button>
            </div>
          </div>

          {#if !isCollapsed && blk.bodyHtmlList.length > 0}
            <div class="ol-body-preview">
              {#each blk.bodyHtmlList.slice(0, 6) as bh}
                {@const plain = stripText(bh)}
                {#if plain}
                  <p class="ol-p">{plain.slice(0, 180)}{plain.length > 180 ? '…' : ''}</p>
                {/if}
              {/each}
              {#if blk.bodyHtmlList.length > 6}
                <div class="ol-more">+{blk.bodyHtmlList.length - 6} more blocks inside this section</div>
              {/if}
            </div>
          {/if}
        </div>
      {/each}
    {/if}
  </div>
</div>

<style>
  .outline-studio {
    flex: 1;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    border-radius: 14px;
    color: var(--ink);
  }
  .ol-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 14px;
    flex-wrap: wrap;
  }
  .ol-title strong {
    display: block;
    font-size: 14px;
  }
  .ol-title small {
    font-size: 11px;
    color: var(--muted);
  }
  .ol-acts {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .ol-btn {
    padding: 4px 10px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .ol-cta {
    padding: 5px 12px;
    border-radius: 8px;
    font-size: 11.5px;
    font-weight: 700;
  }
  .ol-list {
    flex: 1;
    overflow-y: auto;
    padding: 14px 20px 32px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-width: 920px;
    width: 100%;
    margin: 0 auto;
    box-sizing: border-box;
  }
  .ol-empty {
    text-align: center;
    padding: 40px 20px;
    color: var(--muted);
    font-size: 13px;
  }
  .ol-card {
    border-radius: 10px;
    background: rgba(var(--panel-rgb), 0.72);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
    padding: 8px 12px;
    transition: border-color 0.14s ease;
  }
  .ol-card.lvl-2 {
    margin-left: 24px;
  }
  .ol-card.lvl-3 {
    margin-left: 48px;
  }
  .ol-card.drag-over {
    border-top: 2.5px solid var(--brand);
  }
  .ol-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .ol-grip {
    cursor: grab;
    color: var(--muted);
    user-select: none;
  }
  .ol-chev {
    width: 20px;
    height: 20px;
    border-radius: 5px;
    color: var(--accent);
    font-size: 12px;
  }
  .ol-badge {
    padding: 1px 6px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    background: rgba(var(--accent-rgb), 0.18);
    color: var(--accent);
  }
  .ol-heading-btn {
    flex: 1;
    min-width: 0;
    text-align: left;
    font-size: 13.5px;
    font-weight: 700;
    color: var(--ink);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .ol-heading-btn:hover {
    color: var(--accent);
  }
  .ol-meta {
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
  }
  .ol-mini-grp {
    display: flex;
    align-items: center;
    gap: 3px;
  }
  .ol-mini {
    width: 22px;
    height: 22px;
    border-radius: 6px;
    font-size: 11px;
    color: var(--ink);
  }
  .ol-body-preview {
    margin-top: 7px;
    padding-top: 7px;
    padding-left: 26px;
    border-top: 1px dashed rgba(var(--accent-rgb), 0.16);
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .ol-p {
    margin: 0;
    font-size: 12px;
    color: var(--muted);
    line-height: 1.45;
  }
  .ol-more {
    font-size: 10.5px;
    color: var(--accent);
    font-style: italic;
  }
</style>

<script lang="ts">
  import {
    putOfflineMediaBlob,
    sanitizeMediaRelativePath,
    type SlideMediaItem
  } from './slideMeta';

  interface Props {
    open: boolean;
    onInsert: (item: SlideMediaItem) => void;
    onClose: () => void;
  }

  let { open, onInsert, onClose }: Props = $props();

  let sourceTab = $state<'file' | 'media_dir'>('file');
  let mediaKind = $state<'video' | 'audio'>('video');
  let mediaPath = $state('');
  let customTitle = $state('');
  let autoplay = $state(false);
  let loop = $state(false);
  let muted = $state(false);
  let busy = $state(false);
  let errorMsg = $state('');
  let fileInputEl = $state<HTMLInputElement | null>(null);

  function inferKind(filename: string, mime: string): 'video' | 'audio' {
    const low = filename.toLowerCase();
    if (mime.startsWith('audio/') || /\.(mp3|wav|ogg|m4a|aac|flac|opus)$/.test(low)) {
      return 'audio';
    }
    return 'video';
  }

  function makeMediaId(): string {
    return `med_${Math.random().toString(36).slice(2, 9)}`;
  }

  async function handleFileSelected(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    errorMsg = '';
    if (file.size > 120 * 1024 * 1024) {
      errorMsg = 'File exceeds 120 MB limit. For very large videos, place the file in media/ and link by filename.';
      return;
    }
    busy = true;
    try {
      const kind = inferKind(file.name, file.type);
      const id = makeMediaId();
      const blobKey = `${id}_${file.name.replace(/[^a-zA-Z0-9._-]/g, '_')}`;
      await putOfflineMediaBlob(blobKey, file);
      const item: SlideMediaItem = {
        id,
        kind,
        title: customTitle.trim() || file.name,
        srcType: 'idb',
        ref: blobKey,
        mimeType: file.type || (kind === 'video' ? 'video/mp4' : 'audio/mpeg'),
        x: kind === 'video' ? 18 : 24,
        y: kind === 'video' ? 18 : 68,
        w: kind === 'video' ? 64 : 52,
        h: kind === 'video' ? 58 : 16,
        rotation: 0,
        autoplay,
        loop,
        muted
      };
      onInsert(item);
      customTitle = '';
      onClose();
    } catch (err) {
      errorMsg = err instanceof Error ? err.message : 'Could not embed local media file.';
    } finally {
      busy = false;
    }
  }

  function inferMimeType(path: string, kind: 'video' | 'audio'): string {
    const ext = path.split('.').pop()?.toLowerCase() || '';
    const map: Record<string, string> = {
      mp4: 'video/mp4',
      webm: kind === 'audio' ? 'audio/webm' : 'video/webm',
      ogv: 'video/ogg',
      mov: 'video/quicktime',
      mp3: 'audio/mpeg',
      wav: 'audio/wav',
      ogg: 'audio/ogg',
      opus: 'audio/opus',
      m4a: 'audio/mp4',
      aac: 'audio/aac',
      flac: 'audio/flac'
    };
    return map[ext] || (kind === 'video' ? 'video/mp4' : 'audio/mpeg');
  }

  function handleInsertMediaDir() {
    errorMsg = '';
    const clean = sanitizeMediaRelativePath(mediaPath);
    if (!clean) {
      errorMsg = 'Enter a relative filename inside media/ (e.g. demo.mp4 or song_memos/clip.wav).';
      return;
    }
    const kind = inferKind(clean, '') || mediaKind;
    if (!/\.(mp4|webm|ogv|mov|mp3|wav|ogg|opus|m4a|aac|flac)$/i.test(clean)) {
      errorMsg = 'Supported local media formats: mp4, webm, mov, mp3, wav, ogg, opus, m4a, aac, flac.';
      return;
    }
    const item: SlideMediaItem = {
      id: makeMediaId(),
      kind,
      title: customTitle.trim() || clean.split('/').pop() || clean,
      srcType: 'media_url',
      ref: clean,
      mimeType: inferMimeType(clean, kind),
      x: kind === 'video' ? 18 : 24,
      y: kind === 'video' ? 18 : 68,
      w: kind === 'video' ? 64 : 52,
      h: kind === 'video' ? 58 : 16,
      rotation: 0,
      autoplay,
      loop,
      muted
    };
    onInsert(item);
    mediaPath = '';
    customTitle = '';
    onClose();
  }
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="med-backdrop" onclick={onClose}>
    <div class="med-modal aerogel-rain" onclick={(e) => e.stopPropagation()}>
      <div class="med-head hairline-b">
        <div>
          <h3 class="med-title font-juno-serif">Embed Local Video / Audio</h3>
          <p class="med-sub">100% offline playback in Editor, Present Mode & Presenter View</p>
        </div>
        <button type="button" class="med-btn inner-fill" onclick={onClose}>✕</button>
      </div>

      <div class="med-tabs hairline-b">
        <button type="button" class="mtab" class:active={sourceTab === 'file'} onclick={() => { sourceTab = 'file'; errorMsg = ''; }}>
          Pick Local File
        </button>
        <button type="button" class="mtab" class:active={sourceTab === 'media_dir'} onclick={() => { sourceTab = 'media_dir'; errorMsg = ''; }}>
          Link from media/
        </button>
      </div>

      <div class="med-body">
        <label class="field-lbl">
          Display Title (optional)
          <input type="text" class="med-in inner-fill" placeholder="e.g. Product Demo Clip" bind:value={customTitle} />
        </label>

        {#if sourceTab === 'file'}
          <input
            bind:this={fileInputEl}
            type="file"
            accept="video/mp4,video/webm,video/ogg,audio/mpeg,audio/wav,audio/ogg,audio/mp4,audio/webm,audio/flac"
            class="hidden-file"
            onchange={handleFileSelected}
          />
          <button
            type="button"
            class="drop-pick inner-fill"
            disabled={busy}
            onclick={() => fileInputEl?.click()}
          >
            <strong>{busy ? 'Storing offline…' : '🎬 Choose Video or Audio File'}</strong>
            <span>Supports .mp4, .webm, .ogg, .mp3, .wav, .m4a (persisted offline locally)</span>
          </button>
        {:else}
          <label class="field-lbl">
            Relative path under <code>media/</code>
            <input
              type="text"
              class="med-in inner-fill"
              placeholder="e.g. intro.mp4 or song_memos/take1.wav"
              bind:value={mediaPath}
            />
          </label>
          <div class="kind-row">
            <label><input type="radio" bind:group={mediaKind} value="video" /> Video</label>
            <label><input type="radio" bind:group={mediaKind} value="audio" /> Audio</label>
          </div>
          <p class="hint">Files placed inside the workspace <code>media/</code> folder stream directly from <code>/media/&lt;filename&gt;</code>.</p>
        {/if}

        <div class="chk-row">
          <label><input type="checkbox" bind:checked={autoplay} /> Autoplay in Present Mode</label>
          <label><input type="checkbox" bind:checked={loop} /> Loop</label>
          <label><input type="checkbox" bind:checked={muted} /> Muted</label>
        </div>

        {#if errorMsg}
          <div class="err-box">{errorMsg}</div>
        {/if}
      </div>

      <div class="med-foot hairline-t">
        <button type="button" class="med-btn inner-fill" onclick={onClose}>Cancel</button>
        {#if sourceTab === 'media_dir'}
          <button type="button" class="orange-pop-cta go-btn" disabled={busy || !mediaPath.trim()} onclick={handleInsertMediaDir}>
            {busy ? 'Checking…' : 'Embed from media/'}
          </button>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .med-backdrop {
    position: fixed;
    inset: 0;
    z-index: 260;
    background: var(--modal-backdrop, rgba(6, 10, 20, 0.72));
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .med-modal {
    width: min(520px, 94vw);
    border-radius: 20px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.96));
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .med-head {
    padding: 14px 18px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
  }
  .med-title { margin: 0; font-size: 17px; }
  .med-sub { margin: 3px 0 0; font-size: 11.5px; color: var(--muted); }
  .med-tabs {
    display: flex;
    padding: 0 18px;
    gap: 8px;
  }
  .mtab {
    padding: 8px 10px;
    font-size: 12px;
    color: var(--muted);
    border-bottom: 2px solid transparent;
    cursor: pointer;
  }
  .mtab.active {
    color: var(--ink);
    font-weight: 600;
    border-bottom-color: var(--brand, #f97316);
  }
  .med-body {
    padding: 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .field-lbl {
    display: flex;
    flex-direction: column;
    gap: 5px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .med-in {
    border-radius: 9px;
    padding: 7px 10px;
    font-size: 12.5px;
    color: var(--ink);
  }
  .hidden-file { display: none; }
  .drop-pick {
    border: 1.5px dashed rgba(var(--accent-rgb), 0.4);
    border-radius: 14px;
    padding: 22px 14px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    color: var(--ink);
    cursor: pointer;
    text-align: center;
  }
  .drop-pick span {
    font-size: 11px;
    color: var(--muted);
  }
  .kind-row,
  .chk-row {
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    font-size: 12px;
    color: var(--ink);
  }
  .hint {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
  }
  .err-box {
    font-size: 11.5px;
    color: var(--danger-soft);
    background: rgba(239, 68, 68, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.38);
    border-radius: 9px;
    padding: 8px 10px;
  }
  .med-foot {
    padding: 12px 18px;
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
  .med-btn {
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
    cursor: pointer;
  }
  .go-btn {
    padding: 6px 14px;
    border-radius: 9px;
    font-size: 12px;
    font-weight: 600;
    border: none;
    cursor: pointer;
  }
</style>

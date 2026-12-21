<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { LocalAudioRecorder } from '../lib/audioRecorder';
  import {
    ChordSynth,
    countSyllablesInLine,
    endRhymeKey,
    parseChordsOverLyrics,
    transposeChordSymbol,
    transposeLineChords
  } from '../lib/audio/ChordSynth';
  import { engineScheduler } from '../lib/engineScheduler';
  import {
    createSong,
    deleteSong,
    deleteSongMemo,
    findSongRhymes,
    getSongExportUrl,
    listSongs,
    lookupDictionaryWord,
    updateSong,
    uploadSongMemo,
    type DictionaryLookupResult,
    type SongLineItem,
    type SongMemo,
    type SongProject,
    type SongRhymeResult,
    type SongSection
  } from '../lib/bridge';

  interface Props {
    onNotify: (msg: string) => void;
  }

  let { onNotify }: Props = $props();

  const SECTION_PRESETS: Array<{ label: string; color: string }> = [
    { label: 'Verse', color: '#38bdf8' },
    { label: 'Pre-Chorus', color: '#34d399' },
    { label: 'Chorus', color: '#f59e0b' },
    { label: 'Bridge', color: '#a78bfa' },
    { label: 'Outro', color: '#fb7185' }
  ];

  const RHYME_PALETTE = ['#38bdf8', '#f59e0b', '#34d399', '#f472b6', '#a78bfa', '#fb923c'];

  // Audio & mic instances strictly outside Svelte reactivity
  const chordSynth = new ChordSynth();
  const micRecorder = new LocalAudioRecorder();
  let unregScheduler: (() => void) | null = null;
  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let autoScrollTimer: ReturnType<typeof setInterval> | null = null;
  let rehearsalScrollEl = $state<HTMLDivElement | null>(null);

  // Songs state
  let songs = $state<SongProject[]>([]);
  let activeSongId = $state<number | null>(null);
  let title = $state('Untitled Song');
  let artist = $state('');
  let keySig = $state('C');
  let bpm = $state(92);
  let capo = $state(0);
  let sections = $state<SongSection[]>([]);
  let memos = $state<SongMemo[]>([]);
  let saveState = $state<'saved' | 'saving' | 'dirty'>('saved');

  // Songwriting UX toggles
  let showRhymesHighlight = $state(true);
  let rehearsalMode = $state(false);
  let rehearsalScrolling = $state(false);
  let rehearsalSpeed = $state<'slow' | 'med' | 'fast'>('med');

  // Voice memo recording state (per section)
  let recordingSectionId = $state<string | null>(null);
  let recordingStartedAt = 0;
  let micBusy = false;

  // Offline Word Help sidebar (4-language Dictionary & Slang + Rhyme Finder)
  let helpQuery = $state('');
  let helpLoading = $state(false);
  let rhymeRes = $state<SongRhymeResult | null>(null);
  let dictRes = $state<DictionaryLookupResult | null>(null);
  let lastPlayedChord = $state('');

  let unmounted = false;

  function activeLineText(ln: SongLineItem): string {
    if (ln.active_alt >= 0 && ln.active_alt < ln.alternates.length) {
      return ln.alternates[ln.active_alt];
    }
    return ln.text;
  }

  function rhymeMapForSection(sec: SongSection): Map<string, { letter: string; color: string }> {
    const counts = new Map<string, number>();
    for (const ln of sec.lines) {
      const k = endRhymeKey(activeLineText(ln));
      if (k) counts.set(k, (counts.get(k) || 0) + 1);
    }
    const map = new Map<string, { letter: string; color: string }>();
    let idx = 0;
    for (const [k, cnt] of counts.entries()) {
      if (cnt >= 2) {
        const letter = String.fromCharCode(65 + (idx % 26));
        map.set(k, { letter, color: RHYME_PALETTE[idx % RHYME_PALETTE.length] });
        idx += 1;
      }
    }
    return map;
  }

  function hydrateSong(song: SongProject) {
    if (saveTimer) {
      clearTimeout(saveTimer);
      saveTimer = null;
    }
    activeSongId = song.id;
    title = song.title;
    artist = song.artist;
    keySig = song.key_sig;
    bpm = song.bpm;
    capo = song.capo;
    sections = structuredClone(song.sections);
    memos = [...song.memos];
    saveState = 'saved';
    engineScheduler.setUnsaved('word-songwriting', false);
  }

  async function selectSongFromList(nextSong: SongProject) {
    if (activeSongId === nextSong.id) return;
    if (saveTimer || saveState === 'dirty') {
      if (saveTimer) {
        clearTimeout(saveTimer);
        saveTimer = null;
      }
      await persistSong();
      if (unmounted) return;
    }
    hydrateSong(nextSong);
  }

  function scheduleSave() {
    saveState = 'dirty';
    engineScheduler.setUnsaved('word-songwriting', true);
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      void persistSong();
    }, 550);
  }

  async function persistSong() {
    if (unmounted) return;
    saveState = 'saving';
    try {
      if (activeSongId === null) {
        const res = await createSong({ title, artist, key_sig: keySig, bpm, capo, sections });
        if (unmounted) return;
        songs = [res.song, ...songs];
        hydrateSong(res.song);
      } else {
        const res = await updateSong(activeSongId, { title, artist, key_sig: keySig, bpm, capo, sections });
        if (unmounted) return;
        songs = songs.map((s) => (s.id === activeSongId ? res.song : s));
        memos = res.song.memos;
        saveState = 'saved';
        engineScheduler.setUnsaved('word-songwriting', false);
      }
    } catch (err) {
      saveState = 'dirty';
      onNotify(err instanceof Error ? err.message : 'Could not save song.');
    }
  }

  async function handleNewSong() {
    try {
      const res = await createSong({ title: `New Song ${songs.length + 1}` });
      songs = [res.song, ...songs];
      hydrateSong(res.song);
      onNotify(`Created "${res.song.title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create song.');
    }
  }

  async function handleDeleteSong(id: number) {
    try {
      await deleteSong(id);
      songs = songs.filter((s) => s.id !== id);
      if (activeSongId === id) {
        if (songs.length > 0) hydrateSong(songs[0]);
        else await handleNewSong();
      }
      onNotify('Deleted song.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Delete failed.');
    }
  }

  // Whole-song semitone transpose (`-1` / `+1`)
  function transposeSong(delta: number) {
    keySig = transposeChordSymbol(keySig, delta);
    sections = sections.map((sec) => ({
      ...sec,
      lines: sec.lines.map((ln) => ({
        ...ln,
        text: transposeLineChords(ln.text, delta),
        alternates: ln.alternates.map((a) => transposeLineChords(a, delta))
      }))
    }));
    scheduleSave();
    onNotify(`Transposed song ${delta > 0 ? '+1' : '-1'} semitone (Key: ${keySig}).`);
  }

  // Section card operations
  function addSection(label: string, color: string) {
    const count = sections.filter((s) => s.label.toLowerCase().startsWith(label.toLowerCase())).length;
    const nextLabel = count === 0 ? (label === 'Verse' ? 'Verse 1' : label) : `${label} ${count + 1}`;
    const secId = `sec_${Date.now()}_${Math.random().toString(36).slice(2, 5)}`;
    sections = [
      ...sections,
      {
        id: secId,
        label: nextLabel,
        color,
        collapsed: false,
        lines: [{ id: `${secId}_ln_1`, text: `[${keySig}]`, alternates: [], active_alt: -1 }]
      }
    ];
    scheduleSave();
  }

  function moveSection(idx: number, dir: -1 | 1) {
    const nextIdx = idx + dir;
    if (nextIdx < 0 || nextIdx >= sections.length) return;
    const copy = [...sections];
    const tmp = copy[idx];
    copy[idx] = copy[nextIdx];
    copy[nextIdx] = tmp;
    sections = copy;
    scheduleSave();
  }

  function duplicateSection(idx: number) {
    const src = sections[idx];
    if (!src) return;
    const copyId = `sec_${Date.now()}_${Math.random().toString(36).slice(2, 5)}`;
    const dup: SongSection = {
      ...structuredClone(src),
      id: copyId,
      label: `${src.label} (Copy)`,
      lines: src.lines.map((l, i) => ({ ...structuredClone(l), id: `${copyId}_ln_${i + 1}` }))
    };
    const next = [...sections];
    next.splice(idx + 1, 0, dup);
    sections = next;
    scheduleSave();
  }

  function removeSection(idx: number) {
    if (sections.length <= 1) {
      onNotify('Keep at least one section in your song.');
      return;
    }
    sections = sections.filter((_, i) => i !== idx);
    scheduleSave();
  }

  function toggleCollapse(idx: number) {
    sections = sections.map((s, i) => (i === idx ? { ...s, collapsed: !s.collapsed } : s));
    scheduleSave();
  }

  function updateSectionMeta(idx: number, patch: Partial<SongSection>) {
    sections = sections.map((s, i) => (i === idx ? { ...s, ...patch } : s));
    scheduleSave();
  }

  // Line & Alternate Line Version operations
  function addLine(secIdx: number) {
    sections = sections.map((s, i) => {
      if (i !== secIdx) return s;
      return {
        ...s,
        lines: [
          ...s.lines,
          { id: `${s.id}_ln_${Date.now()}`, text: '', alternates: [], active_alt: -1 }
        ]
      };
    });
    scheduleSave();
  }

  function removeLine(secIdx: number, lineIdx: number) {
    sections = sections.map((s, i) => {
      if (i !== secIdx) return s;
      if (s.lines.length <= 1) return s;
      return { ...s, lines: s.lines.filter((_, li) => li !== lineIdx) };
    });
    scheduleSave();
  }

  function updateActiveLineText(secIdx: number, lineIdx: number, val: string) {
    sections = sections.map((s, i) => {
      if (i !== secIdx) return s;
      return {
        ...s,
        lines: s.lines.map((ln, li) => {
          if (li !== lineIdx) return ln;
          if (ln.active_alt >= 0 && ln.active_alt < ln.alternates.length) {
            const alts = [...ln.alternates];
            alts[ln.active_alt] = val;
            return { ...ln, alternates: alts };
          }
          return { ...ln, text: val };
        })
      };
    });
    scheduleSave();
  }

  function saveAlternateTake(secIdx: number, lineIdx: number) {
    sections = sections.map((s, i) => {
      if (i !== secIdx) return s;
      return {
        ...s,
        lines: s.lines.map((ln, li) => {
          if (li !== lineIdx) return ln;
          if (ln.alternates.length >= 3) {
            onNotify('Saved maximum of 3 alternate takes on this line.');
            return ln;
          }
          const currentTxt = activeLineText(ln);
          const nextAlts = [...ln.alternates, currentTxt];
          return { ...ln, alternates: nextAlts, active_alt: nextAlts.length - 1 };
        })
      };
    });
    scheduleSave();
  }

  function selectAlternateTake(secIdx: number, lineIdx: number, altIdx: number) {
    sections = sections.map((s, i) => {
      if (i !== secIdx) return s;
      return {
        ...s,
        lines: s.lines.map((ln, li) => (li === lineIdx ? { ...ln, active_alt: altIdx } : ln))
      };
    });
    scheduleSave();
  }

  // Chord playback
  function hearChord(sym: string) {
    lastPlayedChord = sym;
    chordSynth.playChord(sym);
  }

  // Click-any-word offline Dictionary + Slang + Rhyme lookup
  async function lookupWordHelp(rawWord: string) {
    const clean = rawWord.replace(/[^A-Za-z'-]/g, '').trim();
    if (!clean) return;
    helpQuery = clean;
    helpLoading = true;
    try {
      const [rh, dt] = await Promise.all([findSongRhymes(clean), lookupDictionaryWord(clean, 'all')]);
      if (unmounted) return;
      rhymeRes = rh;
      dictRes = dt;
    } catch {
      // ignore transient error
    } finally {
      if (!unmounted) helpLoading = false;
    }
  }

  // Per-section Voice Memo Recording (strictly releases MediaStream on stop / unmount / tab switch)
  async function toggleSectionMemo(sectionId: string, sectionLabel: string) {
    if (micBusy) return;
    micBusy = true;
    try {
      if (recordingSectionId === sectionId) {
        recordingSectionId = null;
        const dur = Math.max(0.5, (Date.now() - recordingStartedAt) / 1000);
        try {
          const wavBlob = await micRecorder.stop();
          if (unmounted) return;
          if (activeSongId === null) await persistSong();
          if (activeSongId !== null && !unmounted) {
            const res = await uploadSongMemo(activeSongId, sectionId, wavBlob, `${sectionLabel} Take`, dur);
            if (!unmounted) {
              memos = [res.memo, ...memos];
              onNotify(`Saved voice memo for ${sectionLabel} (${dur.toFixed(1)}s).`);
            }
          }
        } catch (err) {
          if (!unmounted) onNotify(err instanceof Error ? err.message : 'Could not save voice memo.');
        }
        return;
      }

      if (recordingSectionId !== null) {
        micRecorder.cancel();
        recordingSectionId = null;
      }
      try {
        await micRecorder.start();
        if (unmounted || !micRecorder.isRecording()) {
          micRecorder.cancel();
          recordingSectionId = null;
          return;
        }
        recordingSectionId = sectionId;
        recordingStartedAt = Date.now();
        onNotify(`Recording voice memo for ${sectionLabel}… Click Stop to save.`);
      } catch (err) {
        micRecorder.cancel();
        recordingSectionId = null;
        if (!unmounted) onNotify(err instanceof Error ? err.message : 'Microphone unavailable.');
      }
    } finally {
      micBusy = false;
    }
  }

  async function removeMemo(memoId: number) {
    if (activeSongId === null) return;
    try {
      await deleteSongMemo(activeSongId, memoId);
      memos = memos.filter((m) => m.id !== memoId);
      onNotify('Deleted voice memo.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete memo.');
    }
  }

  // Rehearsal Auto-Scroll loop
  function stopAutoScroll() {
    rehearsalScrolling = false;
    if (autoScrollTimer) {
      clearInterval(autoScrollTimer);
      autoScrollTimer = null;
    }
  }

  function toggleAutoScroll() {
    if (rehearsalScrolling) {
      stopAutoScroll();
      return;
    }
    rehearsalScrolling = true;
    const stepPx = rehearsalSpeed === 'slow' ? 1 : rehearsalSpeed === 'med' ? 2 : 3.5;
    autoScrollTimer = setInterval(() => {
      if (!rehearsalScrollEl) return;
      rehearsalScrollEl.scrollTop += stepPx;
      if (rehearsalScrollEl.scrollTop + rehearsalScrollEl.clientHeight >= rehearsalScrollEl.scrollHeight - 2) {
        stopAutoScroll();
      }
    }, 40);
  }

  function exportSongFile(fmt: 'md' | 'json') {
    if (activeSongId === null) return;
    const a = document.createElement('a');
    a.href = getSongExportUrl(activeSongId, fmt);
    a.download = `${title || 'song'}.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  onMount(() => {
    unregScheduler = engineScheduler.registerEngine({
      id: 'word-songwriting',
      activePages: ['word'],
      pause: () => {
        chordSynth.stop();
        micRecorder.cancel();
        recordingSectionId = null;
        stopAutoScroll();
      },
      resume: () => {},
      dispose: () => {
        chordSynth.destroy();
        micRecorder.dispose();
        stopAutoScroll();
      }
    });

    void (async () => {
      try {
        const res = await listSongs();
        if (unmounted) return;
        songs = res.songs;
        if (res.songs.length > 0) {
          hydrateSong(res.songs[0]);
        } else {
          await handleNewSong();
        }
      } catch {
        // Fallback offline state
      }
    })();
  });

  onDestroy(() => {
    const needsFlush = (saveTimer !== null || saveState === 'dirty') && activeSongId !== null;
    const flushId = activeSongId;
    const flushPayload = needsFlush
      ? { title, artist, key_sig: keySig, bpm, capo, sections: structuredClone(sections) }
      : null;
    unmounted = true;
    engineScheduler.setUnsaved('word-songwriting', false);
    if (saveTimer) {
      clearTimeout(saveTimer);
      saveTimer = null;
    }
    if (flushId !== null && flushPayload) {
      void updateSong(flushId, flushPayload).catch(() => {});
    }
    stopAutoScroll();
    unregScheduler?.();
    chordSynth.destroy();
    micRecorder.dispose();
  });
</script>

<div class="versh-shell">
  <!-- Top Song Bar -->
  <header class="versh-bar aerogel-rain no-print">
    <div class="vb-left">
      <select
        class="song-sel inner-fill"
        value={activeSongId ?? ''}
        onchange={(e) => {
          const id = Number((e.currentTarget as HTMLSelectElement).value);
          const found = songs.find((s) => s.id === id);
          if (found) void selectSongFromList(found);
        }}
        aria-label="Select song"
      >
        {#each songs as s}
          <option value={s.id}>{s.title}</option>
        {/each}
      </select>
      <button type="button" class="v-btn hairline-all" onclick={handleNewSong}>+ Song</button>
      {#if activeSongId !== null && songs.length > 1}
        <button type="button" class="v-btn hairline-all del" onclick={() => activeSongId && handleDeleteSong(activeSongId)}>
          Delete
        </button>
      {/if}

      <input
        type="text"
        class="v-title inner-fill font-juno-serif"
        bind:value={title}
        oninput={scheduleSave}
        placeholder="Song title"
      />
      <input
        type="text"
        class="v-artist inner-fill"
        bind:value={artist}
        oninput={scheduleSave}
        placeholder="Artist / Writer"
      />
    </div>

    <div class="vb-right">
      <div class="transpose-pill hairline-all">
        <span>Key <strong>{keySig}</strong></span>
        <button type="button" class="tr-btn" onclick={() => transposeSong(-1)} title="Transpose down 1 semitone">−1</button>
        <button type="button" class="tr-btn" onclick={() => transposeSong(1)} title="Transpose up 1 semitone">+1</button>
      </div>

      <label class="mini-meta hairline-all">
        <span>BPM</span>
        <input type="number" min="40" max="240" bind:value={bpm} oninput={scheduleSave} class="num-inp" />
      </label>

      <label class="mini-meta hairline-all">
        <span>Capo</span>
        <input type="number" min="0" max="12" bind:value={capo} oninput={scheduleSave} class="num-inp" />
      </label>

      <button
        type="button"
        class="v-btn hairline-all"
        class:active={showRhymesHighlight}
        onclick={() => (showRhymesHighlight = !showRhymesHighlight)}
      >
        Rhymes
      </button>

      <button
        type="button"
        class="v-btn hairline-all"
        class:active={rehearsalMode}
        onclick={() => {
          rehearsalMode = !rehearsalMode;
          if (!rehearsalMode) stopAutoScroll();
        }}
      >
        {rehearsalMode ? '✎ Edit View' : '▶ Rehearsal View'}
      </button>

      <button type="button" class="v-btn hairline-all" onclick={() => window.print()}>PDF</button>
      <button type="button" class="v-btn hairline-all" onclick={() => exportSongFile('md')}>.md</button>
      <button type="button" class="v-btn hairline-all" onclick={() => exportSongFile('json')}>.json</button>

      <span class="save-badge">{saveState === 'saving' ? 'Saving…' : saveState === 'dirty' ? 'Unsaved' : 'Saved'}</span>
    </div>
  </header>

  {#if rehearsalMode}
    <!-- Distraction-Free Rehearsal Auto-Scroll View -->
    <section class="rehearsal-wrap aerogel-rain">
      <div class="reh-controls hairline-b no-print">
        <div class="reh-title">
          <strong class="font-juno-serif">{title}</strong>
          <span>Key {keySig} · {bpm} BPM {capo > 0 ? `· Capo ${capo}` : ''}</span>
        </div>
        <div class="reh-actions">
          <button type="button" class="v-btn hairline-all" class:active={rehearsalScrolling} onclick={toggleAutoScroll}>
            {rehearsalScrolling ? '⏸ Pause Scroll' : '▶ Auto-Scroll'}
          </button>
          <select
            class="song-sel inner-fill"
            bind:value={rehearsalSpeed}
            onchange={() => {
              if (rehearsalScrolling) {
                stopAutoScroll();
                toggleAutoScroll();
              }
            }}
          >
            <option value="slow">Slow</option>
            <option value="med">Medium</option>
            <option value="fast">Fast</option>
          </select>
        </div>
      </div>

      <div class="reh-sheet" bind:this={rehearsalScrollEl}>
        {#each sections as sec}
          <div class="reh-section" style="--sec-c: {sec.color};">
            <h3 class="reh-sec-lbl">{sec.label}</h3>
            {#each sec.lines as ln}
              {@const tokens = parseChordsOverLyrics(activeLineText(ln))}
              <div class="reh-line">
                {#each tokens as tk}
                  <span class="col-tok">
                    {#if tk.chord}
                      <button type="button" class="chord-chip" onclick={() => hearChord(tk.chord)}>{tk.chord}</button>
                    {:else}
                      <span class="chord-spacer">&nbsp;</span>
                    {/if}
                    <span class="reh-lyric">{tk.lyric || '\u00A0'}</span>
                  </span>
                {/each}
              </div>
            {/each}
          </div>
        {/each}
      </div>
    </section>
  {:else}
    <!-- Main Songwriting Notebook + Offline Word Help Sidebar -->
    <div class="versh-grid">
      <div class="sections-col">
        <!-- Quick Add Section Pills -->
        <div class="add-sec-bar no-print">
          <span class="add-sec-lbl">Add Section:</span>
          {#each SECTION_PRESETS as sp}
            <button
              type="button"
              class="add-sec-pill hairline-all"
              style="--sp-col: {sp.color};"
              onclick={() => addSection(sp.label, sp.color)}
            >
              <span class="sp-dot" style="background: {sp.color};"></span>
              + {sp.label}
            </button>
          {/each}
          {#if lastPlayedChord}
            <span class="chord-heard">♪ Played {lastPlayedChord}</span>
          {/if}
        </div>

        <!-- Collapsible Color-Coded Section Cards -->
        {#each sections as sec, secIdx (sec.id)}
          {@const rhymeMap = showRhymesHighlight ? rhymeMapForSection(sec) : new Map()}
          {@const secMemos = memos.filter((m) => m.section_id === sec.id)}
          <article class="sec-card aerogel-rain" style="--sec-c: {sec.color};">
            <header class="sec-card-head hairline-b">
              <div class="sch-left">
                <span class="sec-bar-dot" style="background: {sec.color};"></span>
                <button type="button" class="chev-btn" onclick={() => toggleCollapse(secIdx)}>
                  {sec.collapsed ? '▸' : '▾'}
                </button>
                <input
                  type="text"
                  class="sec-label-inp"
                  value={sec.label}
                  oninput={(e) => updateSectionMeta(secIdx, { label: (e.currentTarget as HTMLInputElement).value })}
                  aria-label="Section name"
                />
                <input
                  type="color"
                  class="sec-color-pick no-print"
                  value={sec.color}
                  oninput={(e) => updateSectionMeta(secIdx, { color: (e.currentTarget as HTMLInputElement).value })}
                  title="Section color"
                />
              </div>

              <div class="sch-right no-print">
                <button
                  type="button"
                  class="mini-btn hairline-all"
                  class:rec-on={recordingSectionId === sec.id}
                  onclick={() => toggleSectionMemo(sec.id, sec.label)}
                  title="Record voice memo for this section"
                >
                  {recordingSectionId === sec.id ? '■ Stop Memo' : '🎙 Memo'}
                </button>
                <button type="button" class="mini-btn hairline-all" onclick={() => moveSection(secIdx, -1)} title="Move up">↑</button>
                <button type="button" class="mini-btn hairline-all" onclick={() => moveSection(secIdx, 1)} title="Move down">↓</button>
                <button type="button" class="mini-btn hairline-all" onclick={() => duplicateSection(secIdx)} title="Duplicate">Dup</button>
                <button type="button" class="mini-btn hairline-all del" onclick={() => removeSection(secIdx)} title="Delete section">×</button>
              </div>
            </header>

            {#if !sec.collapsed}
              <div class="sec-lines">
                {#each sec.lines as ln, lineIdx (ln.id)}
                  {@const txt = activeLineText(ln)}
                  {@const syl = countSyllablesInLine(txt)}
                  {@const rKey = endRhymeKey(txt)}
                  {@const rInfo = rhymeMap.get(rKey)}
                  {@const tokens = parseChordsOverLyrics(txt)}
                  <div class="line-block">
                    <!-- Clickable Chords-Over-Lyrics Preview (tap chord to hear, click any word for Dictionary/Rhymes) -->
                    <div class="line-preview">
                      <div class="line-tokens">
                        {#each tokens as tk}
                          <span class="col-tok">
                            {#if tk.chord}
                              <button type="button" class="chord-chip" onclick={() => hearChord(tk.chord)}>
                                {tk.chord}
                              </button>
                            {:else}
                              <span class="chord-spacer">&nbsp;</span>
                            {/if}
                            <span class="lyric-words">
                              {#each tk.lyric.split(/(\s+)/) as part}
                                {#if /[A-Za-z]/.test(part)}
                                  <button
                                    type="button"
                                    class="word-tap"
                                    onclick={() => lookupWordHelp(part)}
                                    title="Look up word in Dictionary, Slang & Rhymes"
                                  >
                                    {part}
                                  </button>
                                {:else}
                                  <span>{part}</span>
                                {/if}
                              {/each}
                            </span>
                          </span>
                        {/each}
                      </div>

                      <div class="line-badges">
                        <span class="syl-pill hairline-all" title="Syllable count">{syl} syl</span>
                        {#if rInfo}
                          <span
                            class="rhyme-pill"
                            style="background: {rInfo.color}26; border-color: {rInfo.color}; color: {rInfo.color};"
                            title="End-rhyme group"
                          >
                            {rInfo.letter}
                          </span>
                        {/if}
                      </div>
                    </div>

                    <!-- Inline Editor + Alternate Line Versions -->
                    <div class="line-edit-row no-print">
                      <input
                        type="text"
                        class="line-inp inner-fill"
                        value={txt}
                        placeholder="Type [C]chords inline above lyrics…"
                        oninput={(e) => updateActiveLineText(secIdx, lineIdx, (e.currentTarget as HTMLInputElement).value)}
                      />
                      <div class="alt-controls">
                        {#if ln.alternates.length > 0}
                          <button
                            type="button"
                            class="alt-pill hairline-all"
                            class:active={ln.active_alt === -1}
                            onclick={() => selectAlternateTake(secIdx, lineIdx, -1)}
                          >
                            v1
                          </button>
                          {#each ln.alternates as _a, aIdx}
                            <button
                              type="button"
                              class="alt-pill hairline-all"
                              class:active={ln.active_alt === aIdx}
                              onclick={() => selectAlternateTake(secIdx, lineIdx, aIdx)}
                            >
                              v{aIdx + 2}
                            </button>
                          {/each}
                        {/if}
                        <button
                          type="button"
                          class="alt-pill hairline-all"
                          onclick={() => saveAlternateTake(secIdx, lineIdx)}
                          title="Save alternate version of this line"
                        >
                          + Take
                        </button>
                        <button
                          type="button"
                          class="alt-pill hairline-all del"
                          onclick={() => removeLine(secIdx, lineIdx)}
                          title="Remove line"
                        >
                          ×
                        </button>
                      </div>
                    </div>
                  </div>
                {/each}

                <div class="sec-foot no-print">
                  <button type="button" class="mini-btn hairline-all" onclick={() => addLine(secIdx)}>+ Add Line</button>
                </div>

                {#if secMemos.length > 0}
                  <div class="sec-memos hairline-t no-print">
                    {#each secMemos as m (m.id)}
                      <div class="memo-row">
                        <span class="memo-lbl">🎙 {m.label} ({m.duration_s.toFixed(1)}s)</span>
                        <audio controls preload="none" src={m.url} class="memo-audio"></audio>
                        <button type="button" class="mini-btn del" onclick={() => removeMemo(m.id)}>×</button>
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>
            {/if}
          </article>
        {/each}
      </div>

      <!-- Right Offline Word Help Sidebar (Rhymes + 4-Language Dictionary & Slang) -->
      <aside class="word-help-rail aerogel-rain no-print">
        <div class="wh-head hairline-b">
          <strong class="font-juno-serif">Offline Word Help</strong>
          <small>Rhymes · EN/HIL/TL/ES · Slang</small>
        </div>

        <form
          class="wh-search"
          onsubmit={(e) => {
            e.preventDefault();
            void lookupWordHelp(helpQuery);
          }}
        >
          <input
            type="text"
            class="wh-inp inner-fill"
            bind:value={helpQuery}
            placeholder="Click any lyric word or type…"
          />
          <button type="submit" class="v-btn hairline-all">Find</button>
        </form>

        <div class="wh-body">
          {#if helpLoading}
            <p class="wh-muted">Looking up offline…</p>
          {:else if !rhymeRes && !dictRes}
            <p class="wh-muted">
              Click any word in your lyrics to view exact &amp; slant rhymes, syllable count, synonyms,
              4-language translations, and Boomer–Gen Z slang meanings—100% offline.
            </p>
          {:else}
            {#if rhymeRes && rhymeRes.word}
              <div class="wh-sec">
                <div class="wh-sec-title">
                  <strong>{rhymeRes.word}</strong>
                  <span class="syl-pill hairline-all">{rhymeRes.syllables} syl</span>
                </div>
                {#if rhymeRes.perfect.length > 0}
                  <span class="wh-sub">Perfect Rhymes</span>
                  <div class="chip-cloud">
                    {#each rhymeRes.perfect as rw}
                      <button type="button" class="r-chip hairline-all" onclick={() => lookupWordHelp(rw)}>{rw}</button>
                    {/each}
                  </div>
                {/if}
                {#if rhymeRes.slant.length > 0}
                  <span class="wh-sub">Slant / Vowel Rhymes</span>
                  <div class="chip-cloud">
                    {#each rhymeRes.slant as sw}
                      <button type="button" class="r-chip soft hairline-all" onclick={() => lookupWordHelp(sw)}>{sw}</button>
                    {/each}
                  </div>
                {/if}
              </div>
            {/if}

            {#if dictRes}
              {@const entries = [...dictRes.exact, ...dictRes.cross_matches, ...dictRes.related].slice(0, 8)}
              {#if entries.length > 0}
                <div class="wh-sec hairline-t">
                  <span class="wh-sub">4-Language Dictionary &amp; Slang</span>
                  {#each entries as entry}
                    <div class="dict-mini-card">
                      <div class="dm-top">
                        <strong>{entry.word}</strong>
                        <span class="dm-lang">{entry.lang.toUpperCase()}</span>
                        {#if entry.era}
                          <span class="dm-era">{entry.era}</span>
                        {/if}
                      </div>
                      <p class="dm-def">{entry.plain_meaning || entry.definition}</p>
                      {#if entry.synonyms.length > 0}
                        <p class="dm-syn">Syn: {entry.synonyms.slice(0, 5).join(', ')}</p>
                      {/if}
                    </div>
                  {/each}
                </div>
              {/if}
            {/if}
          {/if}
        </div>
      </aside>
    </div>
  {/if}
</div>

<style>
  .versh-shell {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 10px;
    overflow: hidden;
  }
  .versh-bar {
    border-radius: 16px;
    padding: 8px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
    flex-shrink: 0;
  }
  .vb-left,
  .vb-right {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
  }
  .song-sel,
  .v-title,
  .v-artist {
    padding: 5px 9px;
    border-radius: 9px;
    font-size: 12.5px;
    color: var(--ink);
  }
  .v-title {
    width: 170px;
    font-weight: 600;
  }
  .v-artist {
    width: 120px;
  }
  .v-btn {
    padding: 5px 10px;
    border-radius: 9px;
    font-size: 11.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .v-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .v-btn.del,
  .mini-btn.del,
  .alt-pill.del {
    color: var(--danger-soft, #fca5a5);
  }
  .transpose-pill,
  .mini-meta {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 8px;
    border-radius: 9px;
    font-size: 11.5px;
    background: rgba(var(--bg-rgb), 0.24);
  }
  .tr-btn {
    padding: 2px 6px;
    border-radius: 6px;
    background: rgba(var(--accent-rgb), 0.2);
    color: var(--ink);
    font-weight: 700;
    font-size: 11px;
  }
  .num-inp {
    width: 46px;
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 12px;
    font-weight: 600;
  }
  .save-badge {
    font-size: 11px;
    color: var(--muted);
  }

  .versh-grid {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 1fr 290px;
    gap: 10px;
    overflow: hidden;
  }
  .sections-col {
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding-right: 4px;
  }
  .add-sec-bar {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .add-sec-lbl {
    font-size: 11.5px;
    color: var(--muted);
  }
  .add-sec-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .sp-dot,
  .sec-bar-dot {
    width: 9px;
    height: 9px;
    border-radius: 3px;
    display: inline-block;
  }
  .chord-heard {
    margin-left: auto;
    font-size: 11.5px;
    color: var(--accent);
  }

  .sec-card {
    border-radius: 16px;
    border-left: 4px solid var(--sec-c, var(--accent));
    overflow: hidden;
  }
  .sec-card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 8px 12px;
  }
  .sch-left,
  .sch-right {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .chev-btn {
    color: var(--muted);
    font-size: 13px;
    padding: 2px 4px;
  }
  .sec-label-inp {
    background: transparent;
    border: none;
    color: var(--ink);
    font-weight: 700;
    font-size: 13.5px;
    width: 150px;
  }
  .sec-color-pick {
    width: 22px;
    height: 22px;
    border: none;
    background: transparent;
    cursor: pointer;
  }
  .mini-btn {
    padding: 3px 8px;
    border-radius: 8px;
    font-size: 11px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.22);
  }
  .mini-btn.rec-on {
    background: var(--danger, #dc2626);
    color: #fff;
  }

  .sec-lines {
    padding: 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .line-block {
    display: flex;
    flex-direction: column;
    gap: 5px;
    padding: 7px 9px;
    border-radius: 12px;
    background: rgba(var(--bg-rgb), 0.16);
  }
  .line-preview {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 8px;
  }
  .line-tokens {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    row-gap: 4px;
  }
  .col-tok {
    display: inline-flex;
    flex-direction: column;
    align-items: flex-start;
  }
  .chord-chip {
    font-size: 11.5px;
    font-weight: 700;
    padding: 1px 7px;
    margin-bottom: 2px;
    border-radius: 7px;
    background: var(--brand);
    color: var(--brand-ink);
    cursor: pointer;
  }
  .chord-spacer {
    font-size: 11.5px;
    margin-bottom: 2px;
    opacity: 0;
    pointer-events: none;
  }
  .lyric-words {
    font-size: 14px;
    color: var(--ink);
    white-space: pre-wrap;
  }
  .word-tap {
    padding: 0 1px;
    border-radius: 4px;
    color: inherit;
    font: inherit;
  }
  .word-tap:hover {
    background: rgba(var(--accent-rgb), 0.24);
    text-decoration: underline;
  }
  .line-badges {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
  }
  .syl-pill {
    font-size: 10.5px;
    padding: 2px 7px;
    border-radius: 999px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .rhyme-pill {
    font-size: 10.5px;
    font-weight: 700;
    padding: 1px 7px;
    border-radius: 999px;
    border: 1px solid currentColor;
  }
  .line-edit-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .line-inp {
    flex: 1;
    padding: 5px 8px;
    border-radius: 8px;
    font-size: 12px;
    font-family: ui-monospace, Consolas, monospace;
    color: var(--ink);
  }
  .alt-controls {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .alt-pill {
    padding: 3px 7px;
    border-radius: 7px;
    font-size: 10.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.22);
  }
  .alt-pill.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .sec-foot {
    display: flex;
    justify-content: flex-start;
  }
  .sec-memos {
    padding-top: 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .memo-row {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .memo-lbl {
    font-size: 11.5px;
    color: var(--accent);
  }
  .memo-audio {
    height: 30px;
    max-width: 240px;
  }

  /* Offline Word Help Sidebar */
  .word-help-rail {
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .wh-head {
    padding: 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .wh-head small {
    font-size: 11px;
    color: var(--muted);
  }
  .wh-search {
    display: flex;
    gap: 6px;
    padding: 8px 10px;
  }
  .wh-inp {
    flex: 1;
    padding: 5px 9px;
    border-radius: 9px;
    font-size: 12px;
    color: var(--ink);
  }
  .wh-body {
    flex: 1;
    overflow-y: auto;
    padding: 0 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .wh-muted {
    font-size: 12px;
    color: var(--muted);
    line-height: 1.45;
  }
  .wh-sec {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding-top: 8px;
  }
  .wh-sec-title {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .wh-sub {
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
  }
  .chip-cloud {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }
  .r-chip {
    padding: 3px 8px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .r-chip.soft {
    opacity: 0.82;
  }
  .dict-mini-card {
    padding: 7px 9px;
    border-radius: 10px;
    background: rgba(var(--bg-rgb), 0.2);
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .dm-top {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
  }
  .dm-lang,
  .dm-era {
    font-size: 10px;
    padding: 1px 6px;
    border-radius: 999px;
    background: rgba(var(--accent-rgb), 0.2);
    color: var(--accent);
  }
  .dm-def {
    margin: 0;
    font-size: 11.5px;
    color: var(--ink);
  }
  .dm-syn {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
  }

  /* Rehearsal Auto-Scroll View */
  .rehearsal-wrap {
    flex: 1;
    min-height: 0;
    border-radius: 18px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .reh-controls {
    padding: 10px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .reh-title {
    display: flex;
    align-items: baseline;
    gap: 10px;
  }
  .reh-title span {
    font-size: 12px;
    color: var(--muted);
  }
  .reh-actions {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .reh-sheet {
    flex: 1;
    overflow-y: auto;
    padding: 22px 32px 60px;
    max-width: 780px;
    width: 100%;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 24px;
  }
  .reh-section {
    border-left: 3px solid var(--sec-c, var(--accent));
    padding-left: 14px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .reh-sec-lbl {
    margin: 0;
    font-size: 13px;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: var(--sec-c, var(--accent));
  }
  .reh-line {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    row-gap: 6px;
  }
  .reh-lyric {
    font-size: 19px;
    line-height: 1.5;
    color: var(--ink);
    white-space: pre-wrap;
  }

  @media (max-width: 980px) {
    .versh-grid {
      grid-template-columns: 1fr;
    }
  }
</style>

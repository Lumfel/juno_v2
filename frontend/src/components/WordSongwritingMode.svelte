<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { LocalAudioRecorder } from '../lib/audioRecorder';
  import {
    buildProgressionForKey,
    ChordSynth,
    countSyllablesInLine,
    endRhymeKey,
    formatChordPro,
    KEY_PROGRESSIONS,
    parseChordPro,
    parseChordsOverLyrics,
    transposeChordSymbol,
    transposeLineChords
  } from '../lib/audio/ChordSynth';
  import { engineScheduler } from '../lib/engineScheduler';
  import { isSafeLocalAssetUrl } from '../lib/sanitizeHtml';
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
  let choImportInputEl = $state<HTMLInputElement | null>(null);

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
  let confirmDeleteSongId = $state<number | null>(null);

  // Undo / Redo history (up to 50 snapshots covering lyrics, chords, metadata & section order)
  interface SongSnapshot {
    title: string;
    artist: string;
    keySig: string;
    bpm: number;
    capo: number;
    sections: SongSection[];
  }
  const MAX_SONG_UNDO = 50;
  let undoStack = $state<SongSnapshot[]>([]);
  let redoStack = $state<SongSnapshot[]>([]);
  let lastTextUndoPushAt = 0;

  // Memoized per-line syllable count + rhyme key (keyed by line string, bounded to 2,000 entries)
  const lineMetricsCache = new Map<string, { syllables: number; rhymeKey: string }>();
  function getLineMetrics(lineText: string): { syllables: number; rhymeKey: string } {
    const hit = lineMetricsCache.get(lineText);
    if (hit) return hit;
    const computed = {
      syllables: countSyllablesInLine(lineText),
      rhymeKey: endRhymeKey(lineText)
    };
    if (lineMetricsCache.size >= 2000) {
      const oldest = lineMetricsCache.keys().next().value;
      if (oldest !== undefined) lineMetricsCache.delete(oldest);
    }
    lineMetricsCache.set(lineText, computed);
    return computed;
  }

  function captureSongSnapshot(): SongSnapshot {
    return {
      title,
      artist,
      keySig,
      bpm,
      capo,
      sections: structuredClone(sections)
    };
  }

  function pushUndoSnapshot(coalesceText = false) {
    const now = Date.now();
    if (coalesceText && undoStack.length > 0 && now - lastTextUndoPushAt < 450) {
      return;
    }
    lastTextUndoPushAt = coalesceText ? now : 0;
    const snap = captureSongSnapshot();
    const next = [...undoStack, snap];
    undoStack = next.length > MAX_SONG_UNDO ? next.slice(next.length - MAX_SONG_UNDO) : next;
    redoStack = [];
  }

  function applySongSnapshot(snap: SongSnapshot) {
    title = snap.title;
    artist = snap.artist;
    keySig = snap.keySig;
    bpm = snap.bpm;
    capo = snap.capo;
    sections = structuredClone(snap.sections);
    scheduleSave();
  }

  function undoSong() {
    if (undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    undoStack = undoStack.slice(0, -1);
    const nextRedo = [...redoStack, captureSongSnapshot()];
    redoStack = nextRedo.length > MAX_SONG_UNDO ? nextRedo.slice(nextRedo.length - MAX_SONG_UNDO) : nextRedo;
    lastTextUndoPushAt = 0;
    applySongSnapshot(prev);
  }

  function redoSong() {
    if (redoStack.length === 0) return;
    const nextSnap = redoStack[redoStack.length - 1];
    redoStack = redoStack.slice(0, -1);
    const nextUndo = [...undoStack, captureSongSnapshot()];
    undoStack = nextUndo.length > MAX_SONG_UNDO ? nextUndo.slice(nextUndo.length - MAX_SONG_UNDO) : nextUndo;
    lastTextUndoPushAt = 0;
    applySongSnapshot(nextSnap);
  }

  // Calm collapsible layout drawers (collapsed by default so lyrics own the viewport)
  let showSongsDrawer = $state(false);
  let showHelpDrawer = $state(false);
  let showExportMenu = $state(false);
  let showProgressionMenu = $state(false);
  let activeSecIdxForInsert = $state(0);

  // Songwriting UX toggles
  let showRhymesHighlight = $state(true);
  let rehearsalMode = $state(false);
  let rehearsalScrolling = $state(false);
  let rehearsalSpeed = $state<'slow' | 'med' | 'fast'>('med');

  // Metronome, Tap Tempo & Section Chord Loop
  let metroOn = $state(false);
  let metroBeat = $state(0); // 1..4 when running, 0 when stopped
  let tapTimes: number[] = [];
  let loopingSectionId = $state<string | null>(null);
  let loopingChordSym = $state('');

  // Section Drag-and-Drop Reorder
  let dragSecIdx = $state<number | null>(null);
  let dropSecIdx = $state<number | null>(null);

  // Voice memo recording state (per section)
  let recordingSectionId = $state<string | null>(null);
  let recordingStartedAt = 0;
  let micBusy = false;

  // Offline Word Help sidebar (4-language Dictionary + Rhyme Finder)
  let helpQuery = $state('');
  let helpLoading = $state(false);
  let rhymeRes = $state<SongRhymeResult | null>(null);
  let dictRes = $state<DictionaryLookupResult | null>(null);
  let lastPlayedChord = $state('');

  let unmounted = false;

  const keyProgressionItems = $derived.by(() =>
    KEY_PROGRESSIONS.map((p) => ({
      ...p,
      chords: buildProgressionForKey(keySig, p.roman)
    }))
  );

  function activeLineText(ln: SongLineItem): string {
    if (ln.active_alt >= 0 && ln.active_alt < ln.alternates.length) {
      return ln.alternates[ln.active_alt];
    }
    return ln.text;
  }

  function extractChordsFromSection(sec: SongSection): string[] {
    const out: string[] = [];
    for (const ln of sec.lines) {
      const txt = activeLineText(ln);
      const re = /\[([^\]]+)\]/g;
      let m: RegExpExecArray | null;
      while ((m = re.exec(txt)) !== null) {
        const sym = m[1].trim();
        if (sym) out.push(sym);
      }
    }
    return out;
  }

  function rhymeMapForSection(sec: SongSection): Map<string, { letter: string; color: string }> {
    const counts = new Map<string, number>();
    for (const ln of sec.lines) {
      const k = getLineMetrics(activeLineText(ln)).rhymeKey;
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
    stopMetronome();
    stopChordLoop();
    confirmDeleteSongId = null;
    undoStack = [];
    redoStack = [];
    lastTextUndoPushAt = 0;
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
    confirmDeleteSongId = null;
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
    pushUndoSnapshot();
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
    onNotify(`Transposed ${delta > 0 ? '+1' : '-1'} semitone (Key: ${keySig}).`);
  }

  // Drift-free Web Audio Metronome scheduled on AudioContext.currentTime
  function stopMetronome() {
    metroOn = false;
    metroBeat = 0;
    chordSynth.stopMetronome();
  }

  function startMetronomeTimer() {
    chordSynth.startMetronome(
      () => bpm,
      (beat) => {
        if (unmounted || !metroOn) return;
        metroBeat = beat;
      }
    );
  }

  function toggleMetronome() {
    if (metroOn) {
      stopMetronome();
      return;
    }
    metroOn = true;
    startMetronomeTimer();
  }

  function handleBpmChange() {
    pushUndoSnapshot();
    bpm = Math.max(40, Math.min(240, Math.round(Number(bpm) || 92)));
    scheduleSave();
  }

  function handleTapTempo() {
    const now = performance.now();
    if (tapTimes.length > 0 && now - tapTimes[tapTimes.length - 1] > 2200) {
      tapTimes = [];
    }
    tapTimes.push(now);
    if (tapTimes.length > 6) tapTimes.shift();
    if (tapTimes.length >= 2) {
      let total = 0;
      for (let i = 1; i < tapTimes.length; i += 1) {
        total += tapTimes[i] - tapTimes[i - 1];
      }
      const avgMs = total / (tapTimes.length - 1);
      const nextBpm = Math.max(40, Math.min(240, Math.round(60000 / avgMs)));
      bpm = nextBpm;
      handleBpmChange();
    }
  }

  // Drift-free Per-Section Chord Loop scheduled on AudioContext.currentTime
  function stopChordLoop() {
    loopingSectionId = null;
    loopingChordSym = '';
    chordSynth.stopChordLoop();
  }

  function startChordLoopForSection(sec: SongSection) {
    const fallbackSeq = buildProgressionForKey(keySig, ['I', 'V', 'vi', 'IV']);
    loopingSectionId = sec.id;
    chordSynth.startChordLoop(
      () => bpm,
      (step) => {
        if (unmounted || loopingSectionId !== sec.id) return null;
        const latestSec = sections.find((s) => s.id === sec.id);
        const liveChords = latestSec ? extractChordsFromSection(latestSec) : [];
        const activeSeq = liveChords.length > 0 ? liveChords : fallbackSeq;
        return activeSeq[step % activeSeq.length] || null;
      },
      (sym) => {
        if (unmounted || loopingSectionId !== sec.id) return;
        loopingChordSym = sym;
        lastPlayedChord = sym;
      }
    );
  }

  function toggleSectionChordLoop(sec: SongSection) {
    if (loopingSectionId === sec.id) {
      stopChordLoop();
      return;
    }
    startChordLoopForSection(sec);
  }

  // Key-Aware Progression quick-insert
  function insertProgressionLine(chords: string[], label: string) {
    showProgressionMenu = false;
    pushUndoSnapshot();
    if (sections.length === 0) {
      addSection('Verse', SECTION_PRESETS[0].color, true);
    }
    const targetIdx = Math.max(0, Math.min(sections.length - 1, activeSecIdxForInsert));
    const lineStr = chords.map((c) => `[${c}]   `).join('').trim();
    sections = sections.map((s, i) => {
      if (i !== targetIdx) return s;
      return {
        ...s,
        collapsed: false,
        lines: [
          ...s.lines,
          { id: `${s.id}_ln_${Date.now()}`, text: lineStr, alternates: [], active_alt: -1 }
        ]
      };
    });
    scheduleSave();
    onNotify(`Inserted ${label} (${chords.join(' – ')}) into ${sections[targetIdx]?.label || 'section'}.`);
  }

  // Section card operations
  function addSection(label: string, color: string, skipUndo = false) {
    if (!skipUndo) pushUndoSnapshot();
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
    activeSecIdxForInsert = sections.length - 1;
    scheduleSave();
  }

  function moveSection(idx: number, dir: -1 | 1) {
    const nextIdx = idx + dir;
    if (nextIdx < 0 || nextIdx >= sections.length) return;
    pushUndoSnapshot();
    const copy = [...sections];
    const tmp = copy[idx];
    copy[idx] = copy[nextIdx];
    copy[nextIdx] = tmp;
    sections = copy;
    scheduleSave();
  }

  function reorderSectionDrop(fromIdx: number, toIdx: number) {
    if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || fromIdx >= sections.length || toIdx >= sections.length) {
      return;
    }
    pushUndoSnapshot();
    const copy = [...sections];
    const [moved] = copy.splice(fromIdx, 1);
    copy.splice(toIdx, 0, moved);
    sections = copy;
    activeSecIdxForInsert = toIdx;
    scheduleSave();
  }

  function duplicateSection(idx: number) {
    const src = sections[idx];
    if (!src) return;
    pushUndoSnapshot();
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
    pushUndoSnapshot();
    if (loopingSectionId === sections[idx]?.id) stopChordLoop();
    sections = sections.filter((_, i) => i !== idx);
    scheduleSave();
  }

  function toggleCollapse(idx: number) {
    sections = sections.map((s, i) => (i === idx ? { ...s, collapsed: !s.collapsed } : s));
    scheduleSave();
  }

  function updateSectionMeta(idx: number, patch: Partial<SongSection>) {
    pushUndoSnapshot(true);
    sections = sections.map((s, i) => (i === idx ? { ...s, ...patch } : s));
    scheduleSave();
  }

  // Line & Alternate Line Version operations
  function addLine(secIdx: number) {
    pushUndoSnapshot();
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
    activeSecIdxForInsert = secIdx;
    scheduleSave();
  }

  function removeLine(secIdx: number, lineIdx: number) {
    if ((sections[secIdx]?.lines.length ?? 0) <= 1) return;
    pushUndoSnapshot();
    sections = sections.map((s, i) => {
      if (i !== secIdx) return s;
      if (s.lines.length <= 1) return s;
      return { ...s, lines: s.lines.filter((_, li) => li !== lineIdx) };
    });
    scheduleSave();
  }

  function updateActiveLineText(secIdx: number, lineIdx: number, val: string) {
    pushUndoSnapshot(true);
    activeSecIdxForInsert = secIdx;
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
    pushUndoSnapshot();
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
    pushUndoSnapshot();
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

  // Click-any-word offline Dictionary + Rhyme lookup (opens right drawer cleanly)
  async function lookupWordHelp(rawWord: string) {
    const clean = rawWord.replace(/[^A-Za-z'-]/g, '').trim();
    if (!clean) return;
    showHelpDrawer = true;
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
    showExportMenu = false;
    if (activeSongId === null) return;
    const a = document.createElement('a');
    a.href = getSongExportUrl(activeSongId, fmt);
    a.download = `${title || 'song'}.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function exportChordProFile() {
    showExportMenu = false;
    const cho = formatChordPro({
      title,
      artist,
      key_sig: keySig,
      bpm,
      capo,
      sections
    });
    const blob = new Blob([cho], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const safeName = (title || 'song').replace(/[^A-Za-z0-9 _-]+/g, '').trim() || 'song';
    a.download = `${safeName}.cho`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    onNotify(`Exported "${safeName}.cho" (ChordPro).`);
  }

  function printLyricSheet() {
    showExportMenu = false;
    window.print();
  }

  function triggerChordProImport() {
    showExportMenu = false;
    if (choImportInputEl) {
      choImportInputEl.value = '';
      choImportInputEl.click();
    }
  }

  async function handleChordProFileChange(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    if (file.size > 1024 * 1024) {
      onNotify('ChordPro file is too large (1 MB max).');
      return;
    }
    try {
      const text = await file.text();
      if (unmounted) return;
      const fallbackName = file.name.replace(/\.(cho|chordpro|chopro|txt)$/i, '').trim() || 'Imported Song';
      const parsed = parseChordPro(text, fallbackName);
      const res = await createSong({
        title: parsed.title,
        artist: parsed.artist,
        key_sig: parsed.key_sig,
        bpm: parsed.bpm,
        capo: parsed.capo,
        sections: parsed.sections
      });
      if (unmounted) return;
      songs = [res.song, ...songs];
      hydrateSong(res.song);
      onNotify(`Imported "${res.song.title}" (${parsed.sections.length} section${parsed.sections.length === 1 ? '' : 's'}).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not import ChordPro file.');
    }
  }

  function handleSongKeydown(e: KeyboardEvent) {
    const target = e.target as HTMLElement | null;
    const tag = target?.tagName || '';
    const isTyping = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || Boolean(target?.isContentEditable);
    const mod = e.ctrlKey || e.metaKey;

    if (mod && !e.altKey) {
      const low = e.key.toLowerCase();
      if (low === 's') {
        e.preventDefault();
        if (saveTimer) {
          clearTimeout(saveTimer);
          saveTimer = null;
        }
        void persistSong().then(() => {
          if (!unmounted) onNotify('Song saved.');
        });
        return;
      }
      if (low === 'z' && !e.shiftKey) {
        if (undoStack.length > 0) {
          e.preventDefault();
          undoSong();
        }
        return;
      }
      if (low === 'y' || (low === 'z' && e.shiftKey)) {
        if (redoStack.length > 0) {
          e.preventDefault();
          redoSong();
        }
        return;
      }
    }

    if (e.key === 'Escape') {
      if (showSongsDrawer || showHelpDrawer || showExportMenu || showProgressionMenu || confirmDeleteSongId !== null) {
        e.preventDefault();
        showSongsDrawer = false;
        showHelpDrawer = false;
        showExportMenu = false;
        showProgressionMenu = false;
        confirmDeleteSongId = null;
      }
      return;
    }

    if (e.code === 'Space' && !isTyping && !mod && !e.altKey) {
      e.preventDefault();
      if (loopingSectionId) {
        stopChordLoop();
      } else {
        toggleMetronome();
      }
    }
  }

  onMount(() => {
    unregScheduler = engineScheduler.registerEngine({
      id: 'word-songwriting',
      activePages: ['word'],
      pause: () => {
        stopMetronome();
        stopChordLoop();
        chordSynth.stop();
        micRecorder.cancel();
        recordingSectionId = null;
        stopAutoScroll();
      },
      resume: () => {},
      dispose: () => {
        stopMetronome();
        stopChordLoop();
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
    stopMetronome();
    stopChordLoop();
    stopAutoScroll();
    unregScheduler?.();
    chordSynth.destroy();
    micRecorder.dispose();
  });
</script>

<svelte:window onkeydown={handleSongKeydown} />

<input
  type="file"
  accept=".cho,.chordpro,.chopro,.txt"
  bind:this={choImportInputEl}
  onchange={handleChordProFileChange}
  style="display: none;"
  aria-hidden="true"
/>

<div class="versh-shell">
  <!-- Slim Unified Studio Transport Bar -->
  <header class="versh-bar aerogel-rain no-print">
    <div class="vb-left">
      <button
        type="button"
        class="edge-pill hairline-all"
        class:active={showSongsDrawer}
        onclick={() => (showSongsDrawer = !showSongsDrawer)}
        title="Toggle Songs library drawer"
      >
        ♫ Songs ({songs.length})
      </button>

      <input
        type="text"
        class="v-title inner-fill font-juno-serif"
        bind:value={title}
        oninput={() => {
          pushUndoSnapshot(true);
          scheduleSave();
        }}
        placeholder="Song title"
        aria-label="Song title"
      />
      <input
        type="text"
        class="v-artist inner-fill"
        bind:value={artist}
        oninput={() => {
          pushUndoSnapshot(true);
          scheduleSave();
        }}
        placeholder="Artist"
        aria-label="Artist"
      />
    </div>

    <!-- Combined Slim Transport: Key | Transpose | BPM | Tap | Metronome | Capo -->
    <div class="transport-cluster hairline-all">
      <div class="tc-seg" title="Song Key & Semitone Transpose">
        <span class="tc-lbl">Key</span>
        <strong class="tc-key">{keySig}</strong>
        <button type="button" class="tr-btn" onclick={() => transposeSong(-1)} title="Transpose down 1 semitone">−</button>
        <button type="button" class="tr-btn" onclick={() => transposeSong(1)} title="Transpose up 1 semitone">+</button>
      </div>
      <span class="tc-div"></span>
      <div class="tc-seg" title="Tempo (BPM) & Tap Tempo">
        <span class="tc-lbl">BPM</span>
        <input
          type="number"
          min="40"
          max="240"
          bind:value={bpm}
          onchange={handleBpmChange}
          class="num-inp"
          aria-label="Tempo BPM"
        />
        <button type="button" class="tr-btn" onclick={handleTapTempo} title="Tap repeatedly to set tempo">Tap</button>
      </div>
      <span class="tc-div"></span>
      <div class="tc-seg">
        <button
          type="button"
          class="metro-btn"
          class:active={metroOn}
          onclick={toggleMetronome}
          title={metroOn ? 'Stop Web Audio metronome' : 'Start Web Audio metronome synced to BPM'}
        >
          <span class="metro-dot" class:downbeat={metroBeat === 1} class:tick={metroBeat > 1}></span>
          <span>{metroOn ? `${metroBeat}/4` : 'Click'}</span>
        </button>
      </div>
      <span class="tc-div"></span>
      <label class="tc-seg" title="Capo fret (0–12)">
        <span class="tc-lbl">Capo</span>
        <input type="number" min="0" max="12" bind:value={capo} oninput={scheduleSave} class="num-inp capo-inp" />
      </label>
    </div>

    <div class="vb-right">
      <button
        type="button"
        class="v-btn hairline-all"
        disabled={undoStack.length === 0}
        onclick={undoSong}
        title="Undo (Ctrl+Z)"
        aria-label="Undo"
      >
        ↶
      </button>
      <button
        type="button"
        class="v-btn hairline-all"
        disabled={redoStack.length === 0}
        onclick={redoSong}
        title="Redo (Ctrl+Y)"
        aria-label="Redo"
      >
        ↷
      </button>
      <button
        type="button"
        class="v-btn hairline-all"
        class:active={showRhymesHighlight}
        onclick={() => (showRhymesHighlight = !showRhymesHighlight)}
        title="Highlight end-rhyme groups"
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
        title="Toggle distraction-free Rehearsal auto-scroll view"
      >
        {rehearsalMode ? '✎ Edit' : '▶ Rehearse'}
      </button>

      <div class="drop-anchor">
        <button
          type="button"
          class="v-btn hairline-all"
          class:active={showExportMenu}
          onclick={() => {
            showExportMenu = !showExportMenu;
            showProgressionMenu = false;
          }}
          title="Import or Export ChordPro, Markdown, JSON, or Print Lyric Sheet"
        >
          File ▾
        </button>
        {#if showExportMenu}
          <div class="slim-pop aerogel-rain">
            <button type="button" class="sp-item" onclick={triggerChordProImport}>📥 Import ChordPro (.cho)</button>
            <button type="button" class="sp-item" onclick={printLyricSheet}>🖨 Print Lyric/Chord Sheet</button>
            <button type="button" class="sp-item" onclick={exportChordProFile}>🎸 Export ChordPro (.cho)</button>
            <button type="button" class="sp-item" onclick={() => exportSongFile('md')}>📄 Markdown (.md)</button>
            <button type="button" class="sp-item" onclick={() => exportSongFile('json')}>{'{}'} JSON (.json)</button>
          </div>
        {/if}
      </div>

      <button
        type="button"
        class="edge-pill hairline-all"
        class:active={showHelpDrawer}
        onclick={() => (showHelpDrawer = !showHelpDrawer)}
        title="Toggle Rhymes, Chords & Memos inspector drawer"
      >
        ♪ Studio
      </button>

      <span class="save-badge" title="Auto-saved offline to SQLite">{saveState === 'saving' ? '…' : saveState === 'dirty' ? '●' : '✓'}</span>
    </div>
  </header>

  {#if rehearsalMode}
    <!-- Distraction-Free Rehearsal Auto-Scroll View -->
    <section class="rehearsal-wrap aerogel-rain no-print">
      <div class="reh-controls hairline-b">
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
    <!-- Calm Center-First Workspace with Collapsible Left Songs & Right Studio Drawers -->
    <div
      class="versh-workspace no-print"
      class:has-left={showSongsDrawer}
      class:has-right={showHelpDrawer}
    >
      {#if showSongsDrawer}
        <aside class="songs-drawer aerogel-rain">
          <div class="wh-head hairline-b">
            <div class="dr-head-row">
              <strong class="font-juno-serif">Songs</strong>
              <div class="dr-head-acts">
                <button type="button" class="mini-btn hairline-all" onclick={triggerChordProImport} title="Import ChordPro (.cho)">.cho</button>
                <button type="button" class="mini-btn hairline-all" onclick={handleNewSong}>+ New</button>
              </div>
            </div>
          </div>
          <div class="songs-list">
            {#each songs as s (s.id)}
              <div class="song-row" class:active={s.id === activeSongId}>
                <button type="button" class="song-pick" onclick={() => void selectSongFromList(s)}>
                  <span class="song-name">{s.title || 'Untitled Song'}</span>
                  <small class="song-meta">{s.key_sig} · {s.bpm} BPM</small>
                </button>
                {#if songs.length > 1}
                  {#if confirmDeleteSongId === s.id}
                    <div class="song-del-confirm">
                      <button
                        type="button"
                        class="mini-btn del"
                        onclick={() => void handleDeleteSong(s.id)}
                        title="Confirm permanent delete"
                      >Delete</button>
                      <button
                        type="button"
                        class="mini-btn hairline-all"
                        onclick={() => (confirmDeleteSongId = null)}
                        title="Cancel"
                      >Cancel</button>
                    </div>
                  {:else}
                    <button
                      type="button"
                      class="song-del"
                      title="Delete song"
                      aria-label="Delete song"
                      onclick={() => (confirmDeleteSongId = s.id)}
                    >×</button>
                  {/if}
                {/if}
              </div>
            {/each}
          </div>
        </aside>
      {/if}

      <div class="sections-col">
        <!-- Compact Section & Progression Bar -->
        <div class="add-sec-bar">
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

          <div class="drop-anchor">
            <button
              type="button"
              class="add-sec-pill hairline-all prog-trigger"
              class:active={showProgressionMenu}
              onclick={() => {
                showProgressionMenu = !showProgressionMenu;
                showExportMenu = false;
              }}
              title="Quick-insert a key-aware chord progression into the active section"
            >
              🎹 Progressions ({keySig}) ▾
            </button>
            {#if showProgressionMenu}
              <div class="slim-pop prog-pop aerogel-rain">
                <div class="sp-head">Insert in Key of {keySig}</div>
                {#each keyProgressionItems as pr (pr.id)}
                  <button
                    type="button"
                    class="sp-item prog-item"
                    onclick={() => insertProgressionLine(pr.chords, pr.label)}
                  >
                    <strong>{pr.label}</strong>
                    <span class="prog-chords">{pr.chords.join(' · ')}</span>
                  </button>
                {/each}
              </div>
            {/if}
          </div>

          {#if lastPlayedChord}
            <span class="chord-heard">♪ {lastPlayedChord}</span>
          {/if}
        </div>

        <!-- Collapsible Color-Coded Section Cards (Drag-and-Drop Reorderable) -->
        {#each sections as sec, secIdx (sec.id)}
          {@const rhymeMap = showRhymesHighlight ? rhymeMapForSection(sec) : new Map()}
          {@const secMemos = memos.filter((m) => m.section_id === sec.id)}
          {@const isLooping = loopingSectionId === sec.id}
          <article
            class="sec-card aerogel-rain"
            class:is-drop-over={dropSecIdx === secIdx && dragSecIdx !== null && dragSecIdx !== secIdx}
            style="--sec-c: {sec.color};"
            ondragover={(e) => {
              if (dragSecIdx === null) return;
              e.preventDefault();
              dropSecIdx = secIdx;
            }}
            ondragleave={() => {
              if (dropSecIdx === secIdx) dropSecIdx = null;
            }}
            ondrop={(e) => {
              e.preventDefault();
              if (dragSecIdx !== null) reorderSectionDrop(dragSecIdx, secIdx);
              dragSecIdx = null;
              dropSecIdx = null;
            }}
          >
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <header
              class="sec-card-head hairline-b"
              draggable="true"
              ondragstart={(e) => {
                dragSecIdx = secIdx;
                e.dataTransfer?.setData('text/plain', sec.id);
              }}
              ondragend={() => {
                dragSecIdx = null;
                dropSecIdx = null;
              }}
              onfocusin={() => (activeSecIdxForInsert = secIdx)}
            >
              <div class="sch-left">
                <span class="sec-grip" title="Drag to reorder section">⋮⋮</span>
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
                  class="sec-color-pick"
                  value={sec.color}
                  oninput={(e) => updateSectionMeta(secIdx, { color: (e.currentTarget as HTMLInputElement).value })}
                  title="Section color"
                />
              </div>

              <div class="sch-right">
                <button
                  type="button"
                  class="mini-btn hairline-all"
                  class:loop-on={isLooping}
                  onclick={() => toggleSectionChordLoop(sec)}
                  title={isLooping ? 'Stop chord loop' : 'Loop chords in this section synced to BPM'}
                >
                  {isLooping ? `■ ${loopingChordSym || 'Stop'}` : '▶ Loop Chords'}
                </button>
                <button
                  type="button"
                  class="mini-btn hairline-all"
                  class:rec-on={recordingSectionId === sec.id}
                  onclick={() => toggleSectionMemo(sec.id, sec.label)}
                  title="Record voice memo for this section"
                >
                  {recordingSectionId === sec.id ? '■ Stop' : '🎙'}
                </button>
                <button type="button" class="mini-btn hairline-all" onclick={() => moveSection(secIdx, -1)} title="Move up">↑</button>
                <button type="button" class="mini-btn hairline-all" onclick={() => moveSection(secIdx, 1)} title="Move down">↓</button>
                <button type="button" class="mini-btn hairline-all" onclick={() => duplicateSection(secIdx)} title="Duplicate section">⧉</button>
                <button type="button" class="mini-btn hairline-all del" onclick={() => removeSection(secIdx)} title="Delete section">×</button>
              </div>
            </header>

            {#if !sec.collapsed}
              <div class="sec-lines">
                {#each sec.lines as ln, lineIdx (ln.id)}
                  {@const txt = activeLineText(ln)}
                  {@const metrics = getLineMetrics(txt)}
                  {@const syl = metrics.syllables}
                  {@const rKey = metrics.rhymeKey}
                  {@const rInfo = rhymeMap.get(rKey)}
                  {@const tokens = parseChordsOverLyrics(txt)}
                  <div class="line-block">
                    <!-- Clickable Chords-Over-Lyrics Preview -->
                    <div class="line-preview">
                      <div class="line-tokens">
                        {#each tokens as tk}
                          <span class="col-tok">
                            {#if tk.chord}
                              <button
                                type="button"
                                class="chord-chip"
                                class:is-playing={isLooping && loopingChordSym === tk.chord}
                                onclick={() => hearChord(tk.chord)}
                                title="Tap to hear {tk.chord}"
                              >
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
                                    title="Look up word in Dictionary & Rhymes"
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

                    <!-- Calm Inline Editor (Per-line actions reveal cleanly on hover/focus) -->
                    <div class="line-edit-row">
                      <input
                        type="text"
                        class="line-inp inner-fill"
                        value={txt}
                        placeholder="Type [C]chords inline above lyrics…"
                        onfocus={() => (activeSecIdxForInsert = secIdx)}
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

                <div class="sec-foot">
                  <button type="button" class="mini-btn hairline-all" onclick={() => addLine(secIdx)}>+ Add Line</button>
                </div>

                {#if secMemos.length > 0}
                  <div class="sec-memos hairline-t">
                    {#each secMemos as m (m.id)}
                      <div class="memo-row">
                        <span class="memo-lbl">🎙 {m.label} ({m.duration_s.toFixed(1)}s)</span>
                        {#if isSafeLocalAssetUrl(m.url)}
                          <audio controls preload="none" src={m.url} class="memo-audio"></audio>
                        {/if}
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

      <!-- Collapsible Right Studio Drawer (Rhymes, Chords & Memos) -->
      {#if showHelpDrawer}
        <aside class="word-help-rail aerogel-rain">
          <div class="wh-head hairline-b">
            <div class="dr-head-row">
              <strong class="font-juno-serif">Studio Help</strong>
              <button type="button" class="mini-btn hairline-all" onclick={() => (showHelpDrawer = false)}>×</button>
            </div>
            <small>Rhymes · Key Chords · EN/HIL/TL/ES</small>
          </div>

          <!-- Quick Key Chords Pad -->
          <div class="wh-chord-pad hairline-b">
            <span class="wh-sub">Chords in {keySig} (tap to hear)</span>
            <div class="chip-cloud">
              {#each buildProgressionForKey(keySig, ['I', 'ii', 'iii', 'IV', 'V', 'vi']) as ch (ch)}
                <button type="button" class="chord-chip" onclick={() => hearChord(ch)}>{ch}</button>
              {/each}
            </div>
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
                and 4-language definitions—100% offline.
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
                    <span class="wh-sub">Dictionary</span>
                    {#each entries as entry}
                      <div class="dict-mini-card">
                        <div class="dm-top">
                          <strong>{entry.word}</strong>
                          {#if entry.phonetic}
                            <span class="dm-phon">{entry.phonetic}</span>
                          {/if}
                          <span class="dm-lang">{entry.lang.toUpperCase()}</span>
                        </div>
                        <p class="dm-def">{entry.definitions[0] || ''}</p>
                        {#if entry.synonyms.length > 0}
                          <p class="dm-syn">Syn: {entry.synonyms.slice(0, 5).join(', ')}</p>
                        {/if}
                      </div>
                    {/each}
                  </div>
                {/if}
              {/if}
            {/if}

            {#if memos.length > 0}
              <div class="wh-sec hairline-t">
                <span class="wh-sub">All Voice Memos ({memos.length})</span>
                {#each memos as m (m.id)}
                  <div class="dict-mini-card">
                    <div class="dm-top">
                      <strong>🎙 {m.label}</strong>
                      <span class="dm-lang">{m.duration_s.toFixed(1)}s</span>
                    </div>
                    {#if isSafeLocalAssetUrl(m.url)}
                      <audio controls preload="none" src={m.url} class="memo-audio"></audio>
                    {/if}
                  </div>
                {/each}
              </div>
            {/if}
          </div>
        </aside>
      {/if}
    </div>
  {/if}

  <!-- Dedicated Print Lyric/Chord Sheet (visible only under @media print) -->
  <section class="song-print-sheet" aria-hidden="true">
    <div class="sps-header">
      <h1>{title || 'Untitled Song'}</h1>
      <div class="sps-meta">
        {#if artist.trim()}<span>{artist.trim()}</span> · {/if}
        <span>Key: {keySig}</span> · <span>{bpm} BPM</span>
        {#if capo > 0} · <span>Capo {capo}</span>{/if}
      </div>
    </div>
    {#each sections as sec (sec.id)}
      <div class="sps-section">
        <h2>{sec.label}</h2>
        {#each sec.lines as ln (ln.id)}
          {@const tokens = parseChordsOverLyrics(activeLineText(ln))}
          <div class="sps-line">
            {#each tokens as tk}
              <span class="sps-tok">
                <span class="sps-chord">{tk.chord || '\u00A0'}</span>
                <span class="sps-lyric">{tk.lyric || '\u00A0'}</span>
              </span>
            {/each}
          </div>
        {/each}
      </div>
    {/each}
  </section>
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
    border-radius: 14px;
    padding: 7px 11px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
    flex-shrink: 0;
    position: relative;
    z-index: 20;
  }
  .vb-left,
  .vb-right {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .edge-pill {
    padding: 5px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
    cursor: pointer;
  }
  .edge-pill.active {
    background: var(--brand);
    color: var(--brand-ink);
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
    width: 165px;
    font-weight: 600;
  }
  .v-artist {
    width: 105px;
  }

  /* Slim Unified Transport Bar */
  .transport-cluster {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(var(--bg-rgb), 0.28);
  }
  .tc-seg {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11.5px;
  }
  .tc-lbl {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    font-weight: 600;
  }
  .tc-key {
    min-width: 22px;
    text-align: center;
    color: var(--ink);
  }
  .tc-div {
    width: 1px;
    height: 15px;
    background: rgba(var(--accent-rgb), 0.24);
  }
  .tr-btn {
    padding: 1px 6px;
    border-radius: 6px;
    background: rgba(var(--accent-rgb), 0.18);
    color: var(--ink);
    font-weight: 700;
    font-size: 11px;
    cursor: pointer;
  }
  .tr-btn:hover {
    background: rgba(var(--accent-rgb), 0.34);
  }
  .num-inp {
    width: 42px;
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 12px;
    font-weight: 700;
    text-align: center;
  }
  .capo-inp {
    width: 30px;
  }
  .metro-btn {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.14);
    cursor: pointer;
  }
  .metro-btn.active {
    background: rgba(var(--brand-rgb), 0.28);
    color: var(--ink);
  }
  .metro-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--muted);
    transition: transform 0.08s ease, background-color 0.08s ease;
  }
  .metro-dot.downbeat {
    background: var(--brand);
    transform: scale(1.4);
    box-shadow: 0 0 8px var(--brand);
  }
  .metro-dot.tick {
    background: var(--accent);
    transform: scale(1.15);
  }

  .v-btn {
    padding: 5px 10px;
    border-radius: 9px;
    font-size: 11.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
    cursor: pointer;
  }
  .v-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .mini-btn.del,
  .alt-pill.del,
  .song-del {
    color: var(--danger-soft, #fca5a5);
  }
  .save-badge {
    font-size: 12px;
    color: var(--muted);
    padding: 0 3px;
  }

  .drop-anchor {
    position: relative;
  }
  .slim-pop {
    position: absolute;
    top: calc(100% + 6px);
    right: 0;
    z-index: 80;
    min-width: 196px;
    padding: 6px;
    border-radius: 12px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.98));
    border: 1px solid rgba(var(--accent-rgb), 0.34);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .prog-pop {
    left: 0;
    right: auto;
    min-width: 242px;
  }
  .sp-head {
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    padding: 2px 7px 4px;
  }
  .sp-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 6px 8px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
    text-align: left;
    cursor: pointer;
  }
  .sp-item:hover {
    background: rgba(var(--accent-rgb), 0.2);
  }
  .prog-chords {
    font-family: ui-monospace, Consolas, monospace;
    font-size: 11px;
    color: var(--accent);
  }

  /* Calm Collapsible Grid */
  .versh-workspace {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
    overflow: hidden;
  }
  .versh-workspace.has-left {
    grid-template-columns: 224px minmax(0, 1fr);
  }
  .versh-workspace.has-right {
    grid-template-columns: minmax(0, 1fr) 288px;
  }
  .versh-workspace.has-left.has-right {
    grid-template-columns: 224px minmax(0, 1fr) 288px;
  }

  .songs-drawer,
  .word-help-rail {
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    min-height: 0;
  }
  .dr-head-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .songs-list {
    flex: 1;
    overflow-y: auto;
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .song-row {
    display: flex;
    align-items: center;
    gap: 4px;
    border-radius: 10px;
    padding: 3px 5px;
    background: rgba(var(--bg-rgb), 0.2);
  }
  .song-row.active {
    background: rgba(var(--brand-rgb), 0.22);
    outline: 1px solid rgba(var(--brand-rgb), 0.55);
  }
  .song-pick {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    text-align: left;
    padding: 4px 5px;
    color: var(--ink);
    cursor: pointer;
  }
  .song-name {
    font-size: 12px;
    font-weight: 600;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .song-meta {
    font-size: 10.5px;
    color: var(--muted);
  }
  .song-del {
    padding: 3px 6px;
    font-size: 13px;
    cursor: pointer;
  }

  .sections-col {
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 11px;
    max-width: 880px;
    width: 100%;
    margin: 0 auto;
    padding: 0 4px 28px;
  }
  .add-sec-bar {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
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
    cursor: pointer;
  }
  .add-sec-pill.active,
  .add-sec-pill:hover {
    background: rgba(var(--accent-rgb), 0.2);
  }
  .sp-dot,
  .sec-bar-dot {
    width: 8px;
    height: 8px;
    border-radius: 3px;
    display: inline-block;
  }
  .chord-heard {
    margin-left: auto;
    font-size: 11.5px;
    font-weight: 600;
    color: var(--accent);
  }

  .sec-card {
    border-radius: 16px;
    border-left: 4px solid var(--sec-c, var(--accent));
    overflow: hidden;
    transition: transform 0.12s ease, box-shadow 0.12s ease;
  }
  .sec-card.is-drop-over {
    box-shadow: 0 -3px 0 0 var(--brand), 0 10px 24px rgba(0, 0, 0, 0.25);
  }
  .sec-card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 8px 12px;
    cursor: grab;
  }
  .sec-card-head:active {
    cursor: grabbing;
  }
  .sec-grip {
    color: var(--muted);
    font-size: 12px;
    letter-spacing: -1px;
    user-select: none;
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
    cursor: pointer;
  }
  .sec-label-inp {
    background: transparent;
    border: none;
    color: var(--ink);
    font-weight: 700;
    font-size: 13.5px;
    width: 145px;
  }
  .sec-color-pick {
    width: 20px;
    height: 20px;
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
    cursor: pointer;
  }
  .mini-btn.loop-on {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 700;
  }
  .mini-btn.rec-on {
    background: var(--danger, #dc2626);
    color: #fff;
  }

  .sec-lines {
    padding: 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .line-block {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 7px 10px;
    border-radius: 12px;
    background: rgba(var(--bg-rgb), 0.14);
    transition: background-color 0.14s ease;
  }
  .line-block:hover,
  .line-block:focus-within {
    background: rgba(var(--bg-rgb), 0.24);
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
    transition: transform 0.1s ease, box-shadow 0.1s ease;
  }
  .chord-chip.is-playing {
    transform: scale(1.12);
    box-shadow: 0 0 12px var(--brand);
  }
  .chord-spacer {
    font-size: 11.5px;
    margin-bottom: 2px;
    opacity: 0;
    pointer-events: none;
  }
  .lyric-words {
    font-size: 14.5px;
    color: var(--ink);
    white-space: pre-wrap;
  }
  .word-tap {
    padding: 0 1px;
    border-radius: 4px;
    color: inherit;
    font: inherit;
    cursor: pointer;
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
    font-size: 10px;
    padding: 1px 6px;
    border-radius: 999px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .rhyme-pill {
    font-size: 10px;
    font-weight: 700;
    padding: 1px 6px;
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
    padding: 4px 8px;
    border-radius: 8px;
    font-size: 12px;
    font-family: ui-monospace, Consolas, monospace;
    color: var(--ink);
  }
  /* Calm hover/focus reveal for per-line actions */
  .alt-controls {
    display: flex;
    align-items: center;
    gap: 4px;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.14s ease;
  }
  .line-block:hover .alt-controls,
  .line-block:focus-within .alt-controls {
    opacity: 1;
    pointer-events: auto;
  }
  .alt-pill {
    padding: 3px 7px;
    border-radius: 7px;
    font-size: 10.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
    cursor: pointer;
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

  /* Studio Help Drawer */
  .wh-head {
    padding: 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .wh-head small {
    font-size: 10.5px;
    color: var(--muted);
  }
  .wh-chord-pad {
    padding: 8px 10px;
    display: flex;
    flex-direction: column;
    gap: 6px;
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
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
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
    cursor: pointer;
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
  .dm-phon {
    font-size: 10.5px;
    color: var(--muted);
    font-family: ui-monospace, 'Cascadia Mono', monospace;
  }
  .dm-lang {
    font-size: 10px;
    font-weight: 600;
    color: var(--accent);
    margin-left: auto;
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

  /* Clean Print Lyric/Chord Sheet */
  .song-print-sheet {
    display: none;
  }
  @media print {
    .no-print {
      display: none !important;
    }
    .versh-shell {
      overflow: visible !important;
      height: auto !important;
    }
    .song-print-sheet {
      display: block !important;
      background: #ffffff;
      color: #0f172a;
      padding: 12mm 14mm;
      font-family: Georgia, 'Times New Roman', serif;
    }
    .sps-header {
      border-bottom: 1.5px solid #cbd5e1;
      padding-bottom: 8px;
      margin-bottom: 16px;
    }
    .sps-header h1 {
      margin: 0 0 4px;
      font-size: 22pt;
      color: #0f172a;
    }
    .sps-meta {
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 10pt;
      color: #475569;
    }
    .sps-section {
      margin-bottom: 16px;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    .sps-section h2 {
      margin: 0 0 8px;
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 10.5pt;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: #334155;
    }
    .sps-line {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      margin-bottom: 8px;
    }
    .sps-tok {
      display: inline-flex;
      flex-direction: column;
      align-items: flex-start;
    }
    .sps-chord {
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 9.5pt;
      font-weight: 700;
      color: #1d4ed8;
      margin-bottom: 1px;
      padding-right: 4px;
    }
    .sps-lyric {
      font-size: 12pt;
      line-height: 1.35;
      color: #0f172a;
      white-space: pre-wrap;
    }
  }

  @media (max-width: 980px) {
    .versh-workspace.has-left,
    .versh-workspace.has-right,
    .versh-workspace.has-left.has-right {
      grid-template-columns: 1fr;
    }
  }
  .dr-head-acts,
  .song-del-confirm {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .v-btn:disabled {
    opacity: 0.4;
    cursor: default;
  }
</style>

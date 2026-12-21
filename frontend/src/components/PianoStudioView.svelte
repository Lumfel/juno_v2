<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import SheetMusicEngraver from './SheetMusicEngraver.svelte';
  import {
    OrchestraEngine,
    midiToNoteName,
    type BeatTickPayload,
    type OrchestraInstrument,
    type TrackMixerState
  } from '../lib/audio/OrchestraEngine';
  import { createTwinkleCanvas, type TwinkleCanvasController } from '../lib/audio/TwinkleCanvas';
  import { engineScheduler } from '../lib/engineScheduler';
  import type { ThemeKey } from '../lib/themes';
  import {
    compilePianoRowsToSheet,
    createPianoComposition,
    deletePianoComposition,
    exportPianoMusicXmlBlob,
    exportPianoWavBlob,
    extractPianoRowsFromSheet,
    generatePianoMusicXml,
    listPianoCompositions,
    listPianoTemplates,
    parsePianoSheet,
    savePianoWavToMusic,
    updatePianoComposition,
    type PianoComposition,
    type PianoOrchestraRow,
    type PianoParsedSheet,
    type PianoSectionId,
    type PianoTemplate
  } from '../lib/bridge';

  interface Props {
    themeKey: ThemeKey;
    onNotify: (msg: string) => void;
    onMusicSaved?: () => void;
  }

  let { themeKey, onNotify, onMusicSaved }: Props = $props();

  // Plain-TS audio & floating-note canvas engines strictly OUTSIDE Svelte $state reactivity
  const engine = new OrchestraEngine();
  let twinkleCanvasEl = $state<HTMLCanvasElement | null>(null);
  let twinkleCtrl: TwinkleCanvasController | null = null;
  let unsubNote: (() => void) | null = null;
  let unsubBeat: (() => void) | null = null;
  let unsubState: (() => void) | null = null;
  let unregScheduler: (() => void) | null = null;

  // Section metadata (Orchestral grouping)
  const SECTIONS: Array<{ id: PianoSectionId; label: string; color: string }> = [
    { id: 'keys', label: 'Keys', color: '#38bdf8' },
    { id: 'strings', label: 'Strings', color: '#f59e0b' },
    { id: 'woodwinds', label: 'Woodwinds', color: '#34d399' },
    { id: 'brass', label: 'Brass', color: '#fb7185' },
    { id: 'percussion', label: 'Percussion', color: '#a78bfa' }
  ];

  const SECTION_COLOR_MAP: Record<PianoSectionId, string> = {
    keys: '#38bdf8',
    strings: '#f59e0b',
    woodwinds: '#34d399',
    brass: '#fb7185',
    percussion: '#a78bfa'
  };

  const INSTRUMENT_CATALOG: Array<{
    id: OrchestraInstrument;
    label: string;
    section: PianoSectionId;
    sampleNote: string;
    desc: string;
  }> = [
    { id: 'piano', label: 'Piano', section: 'keys', sampleNote: 'C4', desc: 'Warm acoustic hammer & harmonic decay' },
    { id: 'violin', label: 'Violin', section: 'strings', sampleNote: 'A4', desc: 'Expressive bowed treble strings with vibrato' },
    { id: 'viola', label: 'Viola', section: 'strings', sampleNote: 'D4', desc: 'Rich alto string body (Alto clef)' },
    { id: 'cello', label: 'Cello', section: 'strings', sampleNote: 'G2', desc: 'Deep resonant low strings (Bass clef)' },
    { id: 'flute', label: 'Flute', section: 'woodwinds', sampleNote: 'G5', desc: 'Airy woodwind melody voice' },
    { id: 'clarinet', label: 'Clarinet', section: 'woodwinds', sampleNote: 'E4', desc: 'Warm odd-harmonic woodwind' },
    { id: 'trumpet', label: 'Trumpet', section: 'brass', sampleNote: 'C5', desc: 'Bright brass lead with filter swell' },
    { id: 'drums', label: 'Drums / Timpani', section: 'percussion', sampleNote: 'timpani', desc: 'Kick, snare, hi-hat & resonant timpani' }
  ];

  const DEFAULT_ROWS: PianoOrchestraRow[] = [
    {
      id: 'row_piano',
      name: 'Piano',
      instrument: 'piano',
      section: 'keys',
      bars: ['C4:0.5 G4:0.5 E5:0.5 G4:0.5 C5:1 G4:1', 'A3:0.5 E4:0.5 C5:0.5 E4:0.5 A4:1 E4:1', 'F3:0.5 C4:0.5 A4:0.5 C4:0.5 F4:1 C4:1', 'G3:0.5 D4:0.5 B4:0.5 D4:0.5 G4:2']
    },
    {
      id: 'row_violin',
      name: 'Violin',
      instrument: 'violin',
      section: 'strings',
      bars: ['', '', 'E4:2 G4:1 E4:1', 'D4:2 G4:2']
    },
    {
      id: 'row_cello',
      name: 'Cello',
      instrument: 'cello',
      section: 'strings',
      bars: ['C3:4', 'A2:4', 'F2:4', 'G2:4']
    },
    {
      id: 'row_flute',
      name: 'Flute',
      instrument: 'flute',
      section: 'woodwinds',
      bars: ['', '', 'G5:1.5 E5:0.5 C5:2', 'D5:3 -']
    }
  ];

  // Composition, Row Grid & Sheet State
  let templates = $state<PianoTemplate[]>([]);
  let compositions = $state<PianoComposition[]>([]);
  let activeCompId = $state<number | null>(null);
  let title = $state('Nocturne in Starlight');
  let rows = $state<PianoOrchestraRow[]>(structuredClone(DEFAULT_ROWS));
  let collapsedSections = $state<Record<PianoSectionId, boolean>>({
    keys: false,
    strings: false,
    woodwinds: false,
    brass: false,
    percussion: false
  });
  let sheetCode = $state('');
  let bpm = $state(88);
  let timeSig = $state<'4/4' | '3/4' | '6/8'>('4/4');
  let parsed = $state<PianoParsedSheet | null>(null);
  let mixer = $state<Record<string, TrackMixerState>>({});

  // Panels & Popovers
  let showRawSheet = $state(false);
  let showSheetEngraver = $state(true);
  let showManual = $state(false);
  let addRowInstrument = $state<OrchestraInstrument>('violin');
  let focusedCell = $state<{ rowId: string; barIdx: number } | null>(null);

  // Offline MusicXML 4.0 state
  let musicxml = $state('');
  let xmlParts = $state<string[]>([]);
  let xmlPartFilter = $state('all');

  // Transport, Live Keyboard & Floating Note Pop-Outs
  let isPlaying = $state(false);
  let loopOn = $state(false);
  let metronomeOn = $state(false);
  let humanizeOn = $state(true);
  let beatState = $state<BeatTickPayload>({ beatInBar: 1, bar: 1, isDownbeat: true, running: false });
  let liveInstrument = $state<OrchestraInstrument>('piano');
  let activeMidiKeys = $state<Record<number, boolean>>({});
  let activeTrackFlash = $state<Record<string, string>>({});
  let recentNotes = $state<Array<{ note: string; midi: number; at: number }>>([]);
  let exportingWav = $state(false);

  // Floating DOM note pop-outs anchored directly over pressed keys / active rows
  interface FloatingNoteChip {
    id: number;
    glyph: string;
    label: string;
    leftPct: number;
    color: string;
  }
  const POP_GLYPHS = ['♩', '♪', '♫', '♬'];
  let floatingChips = $state<FloatingNoteChip[]>([]);
  let chipSeq = 0;

  let syncTimer: ReturnType<typeof setTimeout> | null = null;
  let xmlTimer: ReturnType<typeof setTimeout> | null = null;
  const activeTimers = new Set<ReturnType<typeof setTimeout>>();

  const barCount = $derived(Math.max(4, ...rows.map((r) => r.bars.length)));

  // Live Note / Chord Strip detector
  const liveChordReadout = $derived.by(() => {
    const now = Date.now();
    const fresh = recentNotes.filter((n) => now - n.at < 1500);
    if (!fresh.length) return { chord: 'Ready — click keys or press A–K', notes: [] as string[] };
    const uniqByMidi = new Map<number, string>();
    for (const item of fresh) uniqByMidi.set(item.midi, item.note);
    const sortedMidis = Array.from(uniqByMidi.keys()).sort((a, b) => a - b);
    const notes = sortedMidis.map((m) => uniqByMidi.get(m) || midiToNoteName(m));
    if (sortedMidis.length === 1) {
      return { chord: `Note · ${notes[0]}`, notes };
    }
    const pcs = Array.from(new Set(sortedMidis.map((m) => ((m % 12) + 12) % 12))).sort((a, b) => a - b);
    const PITCHES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
    let detected = '';
    for (const root of pcs) {
      const ivs = pcs.map((p) => (p - root + 12) % 12).sort((a, b) => a - b).join(',');
      if (ivs === '0,4,7') detected = `${PITCHES[root]} Major`;
      else if (ivs === '0,3,7') detected = `${PITCHES[root]} Minor`;
      else if (ivs === '0,4,7,11') detected = `${PITCHES[root]} Maj7`;
      else if (ivs === '0,4,7,10') detected = `${PITCHES[root]}7`;
      else if (ivs === '0,3,7,10') detected = `${PITCHES[root]}m7`;
      else if (ivs === '0,3,6') detected = `${PITCHES[root]}dim`;
      else if (ivs === '0,5,7') detected = `${PITCHES[root]}sus4`;
      else if (ivs === '0,2,7') detected = `${PITCHES[root]}sus2`;
      if (detected) break;
    }
    return {
      chord: detected ? `Chord · ${detected}` : `Harmony · ${notes.slice(-4).join(' · ')}`,
      notes: notes.slice(-6)
    };
  });

  // Playable 2-octave keyboard (C3..C5) with computer key shortcuts on C4..C5
  const WHITE_KEYS: Array<{ note: string; midi: number; keyHint?: string; sharp?: { note: string; midi: number; keyHint?: string } }> = [
    { note: 'C3', midi: 48, sharp: { note: 'C#3', midi: 49 } },
    { note: 'D3', midi: 50, sharp: { note: 'D#3', midi: 51 } },
    { note: 'E3', midi: 52 },
    { note: 'F3', midi: 53, sharp: { note: 'F#3', midi: 54 } },
    { note: 'G3', midi: 55, sharp: { note: 'G#3', midi: 56 } },
    { note: 'A3', midi: 57, sharp: { note: 'A#3', midi: 58 } },
    { note: 'B3', midi: 59 },
    { note: 'C4', midi: 60, keyHint: 'A', sharp: { note: 'C#4', midi: 61, keyHint: 'W' } },
    { note: 'D4', midi: 62, keyHint: 'S', sharp: { note: 'D#4', midi: 63, keyHint: 'E' } },
    { note: 'E4', midi: 64, keyHint: 'D' },
    { note: 'F4', midi: 65, keyHint: 'F', sharp: { note: 'F#4', midi: 66, keyHint: 'T' } },
    { note: 'G4', midi: 67, keyHint: 'G', sharp: { note: 'G#4', midi: 68, keyHint: 'Y' } },
    { note: 'A4', midi: 69, keyHint: 'H', sharp: { note: 'A#4', midi: 70, keyHint: 'U' } },
    { note: 'B4', midi: 71, keyHint: 'J' },
    { note: 'C5', midi: 72, keyHint: 'K' }
  ];

  const KEYBOARD_MAP: Record<string, { note: string; midi: number }> = {
    a: { note: 'C4', midi: 60 },
    w: { note: 'C#4', midi: 61 },
    s: { note: 'D4', midi: 62 },
    e: { note: 'D#4', midi: 63 },
    d: { note: 'E4', midi: 64 },
    f: { note: 'F4', midi: 65 },
    t: { note: 'F#4', midi: 66 },
    g: { note: 'G4', midi: 67 },
    y: { note: 'G#4', midi: 68 },
    h: { note: 'A4', midi: 69 },
    u: { note: 'A#4', midi: 70 },
    j: { note: 'B4', midi: 71 },
    k: { note: 'C5', midi: 72 }
  };

  function trackNameForRow(row: PianoOrchestraRow): string {
    // Match backend rows_to_sheet_code track id convention
    const base = row.name.replace(/[^A-Za-z0-9_]+/g, '_').replace(/^_+|_+$/g, '') || row.instrument;
    return base;
  }

  function getRowMixer(row: PianoOrchestraRow): TrackMixerState {
    const key = trackNameForRow(row);
    return mixer[key] ?? mixer[row.instrument] ?? { muted: false, solo: false, volume: 0.85, pan: 0 };
  }

  function updateRowMixer(row: PianoOrchestraRow, patch: Partial<TrackMixerState>) {
    const key = trackNameForRow(row);
    const cur = getRowMixer(row);
    mixer = { ...mixer, [key]: { ...cur, ...patch } };
    syncEngineConfig();
  }

  function syncEngineConfig() {
    engine.setConfig({
      bpm,
      beatsPerBar: parsed?.beats_per_bar ?? (timeSig === '4/4' ? 4 : 3),
      loop: loopOn,
      metronome: metronomeOn,
      humanize: humanizeOn,
      mixer
    });
  }

  function ensureTrackMixerEntries(p: PianoParsedSheet) {
    const next: Record<string, TrackMixerState> = { ...mixer };
    let changed = false;
    for (const tr of p.tracks) {
      if (!next[tr.name]) {
        next[tr.name] = { muted: false, solo: false, volume: 0.85, pan: 0 };
        changed = true;
      }
    }
    if (changed) mixer = next;
  }

  function spawnKeyPopChip(label: string, xNorm: number, color = '') {
    const id = ++chipSeq;
    const glyph = POP_GLYPHS[id % POP_GLYPHS.length];
    const leftPct = Math.max(4, Math.min(94, xNorm * 100));
    floatingChips = [...floatingChips.slice(-14), { id, glyph, label, leftPct, color }];
    const t = setTimeout(() => {
      activeTimers.delete(t);
      floatingChips = floatingChips.filter((c) => c.id !== id);
    }, 860);
    activeTimers.add(t);
  }

  function recordRecentNote(midi: number, instrument: OrchestraInstrument) {
    const note = midiToNoteName(midi, instrument);
    const now = Date.now();
    recentNotes = [...recentNotes.filter((n) => now - n.at < 1400).slice(-7), { note, midi, at: now }];
    return note;
  }

  let runSeq = 0;
  let unmounted = false;

  async function refreshMusicXml() {
    if (unmounted || !sheetCode.trim()) return;
    try {
      const res = await generatePianoMusicXml({
        title,
        sheet_code: sheetCode,
        bpm,
        time_sig: timeSig,
        rows,
        part_filter: xmlPartFilter === 'all' ? null : xmlPartFilter
      });
      if (unmounted) return;
      musicxml = res.musicxml;
      xmlParts = res.parts;
      if (res.truncated && res.warnings?.length) {
        onNotify(res.warnings[res.warnings.length - 1]);
      }
    } catch {
      // Keep last valid SVG engraving while user edits partial tokens
    }
  }

  function scheduleXmlRefresh() {
    if (xmlTimer) clearTimeout(xmlTimer);
    xmlTimer = setTimeout(() => {
      void refreshMusicXml();
    }, 320);
  }

  async function syncFromRows() {
    if (unmounted) return;
    try {
      const res = await compilePianoRowsToSheet(rows, bpm, timeSig);
      if (unmounted) return;
      sheetCode = res.sheet_code;
      parsed = res.parsed;
      ensureTrackMixerEntries(res.parsed);
      syncEngineConfig();
      scheduleXmlRefresh();
    } catch {
      // Ignore partial editing state
    }
  }

  function scheduleRowsSync() {
    engineScheduler.setUnsaved('piano', true);
    if (syncTimer) clearTimeout(syncTimer);
    syncTimer = setTimeout(() => {
      void syncFromRows();
    }, 220);
  }

  async function syncFromRawSheet(syncTempo = false): Promise<PianoParsedSheet | null> {
    try {
      const res = await parsePianoSheet(sheetCode, bpm, timeSig);
      if (unmounted) return null;
      parsed = res;
      if (syncTempo) {
        bpm = res.bpm;
        timeSig = res.time_sig;
      }
      ensureTrackMixerEntries(res);
      syncEngineConfig();
      const extracted = await extractPianoRowsFromSheet(sheetCode, bpm, timeSig);
      if (!unmounted && extracted.rows.length > 0) {
        rows = extracted.rows;
        if (extracted.truncated && extracted.warnings?.length) {
          onNotify(extracted.warnings[extracted.warnings.length - 1]);
        }
      }
      scheduleXmlRefresh();
      return res;
    } catch {
      return null;
    }
  }

  function scheduleRawSheetSync() {
    engineScheduler.setUnsaved('piano', true);
    if (syncTimer) clearTimeout(syncTimer);
    syncTimer = setTimeout(() => {
      void syncFromRawSheet(false);
    }, 280);
  }

  // Row-by-row grid mutations
  function addRow() {
    const meta = INSTRUMENT_CATALOG.find((i) => i.id === addRowInstrument) ?? INSTRUMENT_CATALOG[0];
    const count = rows.filter((r) => r.instrument === meta.id).length;
    const newRow: PianoOrchestraRow = {
      id: `row_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      name: count === 0 ? meta.label : `${meta.label} ${count + 1}`,
      instrument: meta.id,
      section: meta.section,
      bars: Array.from({ length: barCount }, () => '')
    };
    rows = [...rows, newRow];
    collapsedSections = { ...collapsedSections, [meta.section]: false };
    scheduleRowsSync();
  }

  function removeRow(rowId: string) {
    if (rows.length <= 1) {
      onNotify('Keep at least one instrument row in the orchestra.');
      return;
    }
    rows = rows.filter((r) => r.id !== rowId);
    scheduleRowsSync();
  }

  function moveRow(rowId: string, dir: -1 | 1) {
    const idx = rows.findIndex((r) => r.id === rowId);
    if (idx === -1) return;
    const sec = rows[idx].section;
    // Find nearest neighbor in the same section
    let swapIdx = idx + dir;
    while (swapIdx >= 0 && swapIdx < rows.length && rows[swapIdx].section !== sec) {
      swapIdx += dir;
    }
    if (swapIdx < 0 || swapIdx >= rows.length) return;
    const copy = [...rows];
    const tmp = copy[idx];
    copy[idx] = copy[swapIdx];
    copy[swapIdx] = tmp;
    rows = copy;
    scheduleRowsSync();
  }

  function updateRowMeta(rowId: string, patch: Partial<PianoOrchestraRow>) {
    rows = rows.map((r) => (r.id === rowId ? { ...r, ...patch } : r));
    scheduleRowsSync();
  }

  function updateBarCell(rowId: string, barIdx: number, val: string) {
    rows = rows.map((r) => {
      if (r.id !== rowId) return r;
      const bars = [...r.bars];
      bars[barIdx] = val;
      return { ...r, bars };
    });
    scheduleRowsSync();
  }

  function addBarColumn() {
    if (barCount >= 32) {
      onNotify('Reached 32 bars maximum for grid view.');
      return;
    }
    rows = rows.map((r) => ({ ...r, bars: [...r.bars, ''] }));
    scheduleRowsSync();
  }

  function removeLastBarColumn() {
    if (barCount <= 1) return;
    rows = rows.map((r) => ({ ...r, bars: r.bars.slice(0, -1) }));
    scheduleRowsSync();
  }

  function insertTokenIntoFocusedBar(tok: string) {
    if (!focusedCell) {
      const first = rows[0];
      if (!first) return;
      focusedCell = { rowId: first.id, barIdx: 0 };
    }
    const { rowId, barIdx } = focusedCell;
    const target = rows.find((r) => r.id === rowId);
    if (!target) return;
    const cur = (target.bars[barIdx] || '').trim();
    updateBarCell(rowId, barIdx, cur ? `${cur} ${tok}` : tok);
  }

  async function handleRunSheet() {
    const seq = ++runSeq;
    let res: PianoParsedSheet | null = null;
    if (showRawSheet) {
      res = await syncFromRawSheet(false);
    } else {
      try {
        const compiled = await compilePianoRowsToSheet(rows, bpm, timeSig);
        sheetCode = compiled.sheet_code;
        parsed = compiled.parsed;
        res = compiled.parsed;
        ensureTrackMixerEntries(compiled.parsed);
      } catch {
        res = null;
      }
    }
    if (unmounted || seq !== runSeq) return;
    if (!res || res.events.length === 0) {
      onNotify('Add at least one note to any bar cell, or load a starter template.');
      return;
    }
    syncEngineConfig();
    engine.playScore(res.events, {
      bpm,
      totalBeats: res.total_beats,
      beatsPerBar: res.beats_per_bar
    });
    void refreshMusicXml();
  }

  function handleStop() {
    engine.stop();
  }

  function flashMidiKey(midi: number) {
    activeMidiKeys = { ...activeMidiKeys, [midi]: true };
    const t = setTimeout(() => {
      activeTimers.delete(t);
      const copy = { ...activeMidiKeys };
      delete copy[midi];
      activeMidiKeys = copy;
    }, 240);
    activeTimers.add(t);
  }

  function flashRowTrack(trackName: string, noteLabel: string) {
    activeTrackFlash = { ...activeTrackFlash, [trackName]: noteLabel };
    const t = setTimeout(() => {
      activeTimers.delete(t);
      const copy = { ...activeTrackFlash };
      delete copy[trackName];
      activeTrackFlash = copy;
    }, 320);
    activeTimers.add(t);
  }

  function playKeyNote(note: string, midi: number) {
    flashMidiKey(midi);
    engine.playNotePreview(liveInstrument, note, 0.72, 0.88);
    // If a bar cell is focused, double-clicking or holding Shift appends it directly!
  }

  function previewInstrument(inst: OrchestraInstrument, sampleNote: string) {
    liveInstrument = inst;
    engine.playNotePreview(inst, sampleNote, 0.75, 0.9);
  }

  async function loadTemplate(tpl: PianoTemplate) {
    engine.stop();
    activeCompId = null;
    title = tpl.title;
    sheetCode = tpl.sheet_code;
    bpm = tpl.bpm;
    timeSig = tpl.time_sig;
    mixer = {};
    xmlPartFilter = 'all';
    await syncFromRawSheet(true);
    engineScheduler.setUnsaved('piano', false);
    onNotify(`Loaded starter score "${tpl.title}".`);
  }

  async function loadComposition(comp: PianoComposition) {
    engine.stop();
    activeCompId = comp.id;
    title = comp.title;
    sheetCode = comp.sheet_code;
    bpm = comp.bpm;
    timeSig = comp.time_sig;
    xmlPartFilter = 'all';
    const nextMix: Record<string, TrackMixerState> = {};
    for (const [k, v] of Object.entries(comp.mixer || {})) {
      nextMix[k] = {
        muted: Boolean(v.muted),
        solo: Boolean(v.solo),
        volume: typeof v.volume === 'number' ? v.volume : 0.85,
        pan: typeof v.pan === 'number' ? v.pan : 0
      };
    }
    mixer = nextMix;
    if (comp.rows && comp.rows.length > 0) {
      rows = comp.rows;
      await syncFromRows();
    } else {
      await syncFromRawSheet(false);
    }
    engineScheduler.setUnsaved('piano', false);
  }

  async function saveComposition() {
    try {
      const compiled = await compilePianoRowsToSheet(rows, bpm, timeSig);
      sheetCode = compiled.sheet_code;
      parsed = compiled.parsed;
      if (activeCompId !== null) {
        const res = await updatePianoComposition(activeCompId, {
          title,
          sheet_code: sheetCode,
          bpm,
          time_sig: timeSig,
          mixer,
          rows
        });
        compositions = compositions.map((c) => (c.id === activeCompId ? res.composition : c));
        onNotify(`Saved "${res.composition.title}".`);
      } else {
        const res = await createPianoComposition({
          title,
          sheet_code: sheetCode,
          bpm,
          time_sig: timeSig,
          mixer,
          rows
        });
        activeCompId = res.composition.id;
        compositions = [res.composition, ...compositions];
        onNotify(`Saved new score "${res.composition.title}" to juno.db.`);
      }
      engineScheduler.setUnsaved('piano', false);
      void refreshMusicXml();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not save composition.');
    }
  }

  async function removeComposition(id: number) {
    try {
      await deletePianoComposition(id);
      compositions = compositions.filter((c) => c.id !== id);
      if (activeCompId === id) activeCompId = null;
      onNotify('Deleted saved composition.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Delete failed.');
    }
  }

  async function handleDownloadWav() {
    if (exportingWav) return;
    exportingWav = true;
    try {
      const blob = await exportPianoWavBlob({ title, sheet_code: sheetCode, bpm, time_sig: timeSig, mixer });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${(title || 'juno_piece').replace(/[^A-Za-z0-9._ -]+/g, '') || 'juno_piece'}.wav`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      onNotify(`Exported offline .wav for "${title}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'WAV export failed.');
    } finally {
      exportingWav = false;
    }
  }

  async function handleSaveToMusicFolder() {
    if (exportingWav) return;
    exportingWav = true;
    try {
      const res = await savePianoWavToMusic({ title, sheet_code: sheetCode, bpm, time_sig: timeSig, mixer });
      onMusicSaved?.();
      onNotify(`Saved ${res.filename} (${res.duration_seconds}s) into Juno music folder.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Save to music folder failed.');
    } finally {
      exportingWav = false;
    }
  }

  async function handleDownloadMusicXml() {
    try {
      const blob = await exportPianoMusicXmlBlob({
        title,
        sheet_code: sheetCode,
        bpm,
        time_sig: timeSig,
        rows,
        part_filter: xmlPartFilter === 'all' ? null : xmlPartFilter
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${(title || 'juno_score').replace(/[^A-Za-z0-9._ -]+/g, '') || 'juno_score'}.musicxml`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      onNotify(`Downloaded MuseScore-compatible "${a.download}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'MusicXML export failed.');
    }
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    const tag = (document.activeElement?.tagName || '').toUpperCase();
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    const hit = KEYBOARD_MAP[e.key.toLowerCase()];
    if (hit) {
      e.preventDefault();
      playKeyNote(hit.note, hit.midi);
    }
  }

  $effect(() => {
    void themeKey;
    twinkleCtrl?.refreshPalette();
  });

  $effect(() => {
    void bpm;
    void loopOn;
    void metronomeOn;
    void humanizeOn;
    syncEngineConfig();
  });

  onMount(() => {
    if (twinkleCanvasEl) {
      twinkleCtrl = createTwinkleCanvas(twinkleCanvasEl);
    }

    unregScheduler = engineScheduler.registerEngine({
      id: 'piano-orchestra',
      activePages: ['piano'],
      pause: () => {
        engine.suspendAndStop();
        twinkleCtrl?.setPaused(true);
      },
      resume: () => {
        twinkleCtrl?.setPaused(false);
      },
      dispose: () => {
        engine.destroy();
        twinkleCtrl?.destroy();
      }
    });

    unsubNote = engine.onNoteTrigger((payload) => {
      const label = recordRecentNote(payload.midi, payload.instrument);
      const rowMatch = rows.find((r) => trackNameForRow(r) === payload.track || r.instrument === payload.instrument);
      const secColor = rowMatch ? SECTION_COLOR_MAP[rowMatch.section] : '';
      twinkleCtrl?.burst(payload.xNorm, payload.velocity, label, secColor);
      spawnKeyPopChip(label, payload.xNorm, secColor);
      flashMidiKey(payload.midi);
      flashRowTrack(payload.track, label);
    });
    unsubBeat = engine.onBeatTick((b) => {
      beatState = b;
    });
    unsubState = engine.onStateChange((r) => {
      isPlaying = r;
    });

    window.addEventListener('keydown', handleWindowKeydown);

    void (async () => {
      try {
        const [tplRes, compRes] = await Promise.all([listPianoTemplates(), listPianoCompositions()]);
        if (unmounted) return;
        templates = tplRes.templates;
        compositions = compRes.compositions;
        if (compRes.compositions.length > 0) {
          await loadComposition(compRes.compositions[0]);
        } else if (tplRes.templates.length > 0) {
          await loadTemplate(tplRes.templates[0]);
        } else {
          await syncFromRows();
        }
      } catch {
        await syncFromRows();
      }
    })();
  });

  onDestroy(() => {
    unmounted = true;
    runSeq += 1;
    engineScheduler.setUnsaved('piano', false);
    if (syncTimer) clearTimeout(syncTimer);
    if (xmlTimer) clearTimeout(xmlTimer);
    for (const t of activeTimers) clearTimeout(t);
    activeTimers.clear();
    window.removeEventListener('keydown', handleWindowKeydown);
    unregScheduler?.();
    unsubNote?.();
    unsubBeat?.();
    unsubState?.();
    twinkleCtrl?.destroy();
    engine.destroy();
  });
</script>

<div class="piano-shell">
  <!-- Top Transport & Score Controls -->
  <header class="piano-topbar aerogel-rain no-print">
    <div class="tb-left">
      <input
        type="text"
        class="title-inp inner-fill font-juno-serif"
        bind:value={title}
        aria-label="Composition title"
      />
      <button type="button" class="run-btn" onclick={handleRunSheet}>
        ▶ Run
      </button>
      <button type="button" class="stop-btn hairline-all" disabled={!isPlaying} onclick={handleStop}>
        ■ Stop
      </button>

      <label class="bpm-ctrl hairline-all">
        <span>BPM</span>
        <input type="range" min="48" max="200" bind:value={bpm} class="juno-slider bpm-slider" />
        <strong>{bpm}</strong>
      </label>

      <select
        class="ts-sel inner-fill"
        bind:value={timeSig}
        onchange={() => scheduleRowsSync()}
        aria-label="Time signature"
      >
        <option value="4/4">4/4</option>
        <option value="3/4">3/4</option>
        <option value="6/8">6/8</option>
      </select>

      <button type="button" class="pill-toggle hairline-all" class:on={loopOn} onclick={() => (loopOn = !loopOn)}>
        Loop
      </button>
      <button
        type="button"
        class="pill-toggle hairline-all"
        class:on={metronomeOn}
        onclick={() => (metronomeOn = !metronomeOn)}
      >
        Metronome
      </button>
      <button
        type="button"
        class="pill-toggle hairline-all"
        class:on={humanizeOn}
        onclick={() => (humanizeOn = !humanizeOn)}
      >
        Humanize
      </button>

      <div class="beat-pill hairline-all" class:pulse={isPlaying && beatState.isDownbeat}>
        Bar {beatState.bar} · Beat {beatState.beatInBar}
      </div>
    </div>

    <div class="tb-right">
      <button
        type="button"
        class="act-btn hairline-all"
        class:on={showSheetEngraver}
        onclick={() => {
          showSheetEngraver = !showSheetEngraver;
          if (showSheetEngraver) void refreshMusicXml();
        }}
      >
        🎼 Sheet Music
      </button>
      <button
        type="button"
        class="act-btn hairline-all"
        class:on={showRawSheet}
        onclick={() => (showRawSheet = !showRawSheet)}
      >
        Sheet Code
      </button>
      <button type="button" class="act-btn hairline-all" onclick={saveComposition}>Save</button>
      <button type="button" class="act-btn hairline-all" disabled={exportingWav} onclick={handleDownloadWav}>
        .wav
      </button>
      <button type="button" class="act-btn hairline-all" disabled={exportingWav} onclick={handleSaveToMusicFolder}>
        + Music
      </button>
      <button
        type="button"
        class="act-btn hairline-all manual-btn"
        class:on={showManual}
        onclick={() => (showManual = !showManual)}
      >
        ? Manual
      </button>
    </div>
  </header>

  <!-- Main Workspace -->
  <div class="piano-body">
    <!-- Left Saved Scores & Starter Templates Rail -->
    <aside class="comp-rail aerogel-rain no-print">
      <div class="rail-sec">
        <span class="rail-label">Saved Scores</span>
        {#if compositions.length === 0}
          <p class="empty-hint">Click Save to keep your score in juno.db.</p>
        {:else}
          <div class="rail-list">
            {#each compositions as c}
              <div class="comp-row" class:active={activeCompId === c.id}>
                <button type="button" class="comp-open" onclick={() => loadComposition(c)}>
                  <strong>{c.title}</strong>
                  <small>{c.bpm} BPM · {c.time_sig}</small>
                </button>
                <button
                  type="button"
                  class="del-x"
                  onclick={() => removeComposition(c.id)}
                  title="Delete composition"
                >
                  ×
                </button>
              </div>
            {/each}
          </div>
        {/if}
      </div>

      <div class="rail-sec hairline-t">
        <span class="rail-label">Starter Templates</span>
        <div class="rail-list">
          {#each templates as tpl}
            <button type="button" class="tpl-card hairline-all" onclick={() => loadTemplate(tpl)}>
              <strong>{tpl.title}</strong>
              <small>{tpl.bpm} BPM · {tpl.time_sig}</small>
            </button>
          {/each}
        </div>
      </div>

      <div class="rail-sec hairline-t">
        <span class="rail-label">Quick Insert (Active Bar)</span>
        <div class="quick-tokens">
          {#each ['C4', 'E4', 'G4', 'A4', 'C5', '[C4 E4 G4]:2', '[A3 C4 E4]:2', '[F3 A3 C4]:2', '[G3 B3 D4]:2', '-', '~'] as tok}
            <button type="button" class="qtok hairline-all" onclick={() => insertTokenIntoFocusedBar(tok)}>
              {tok}
            </button>
          {/each}
        </div>
      </div>
    </aside>

    <!-- Center: Row-by-Row Orchestration Grid + Sheet Music + Note Pop-Out Keyboard -->
    <div class="studio-main">
      <!-- 1. Row-by-Row Orchestration Grid -->
      <section class="orch-grid-card aerogel-rain no-print">
        <header class="grid-head hairline-b">
          <div class="grid-head-left">
            <strong class="font-juno-serif">Row-by-Row Orchestration</strong>
            <span class="meta-pill hairline-all">
              {rows.length} rows · {barCount} bars · {parsed?.note_count ?? 0} notes
            </span>
          </div>
          <div class="grid-head-right">
            <select
              class="add-inst-sel inner-fill"
              bind:value={addRowInstrument}
              aria-label="Instrument to add"
            >
              {#each INSTRUMENT_CATALOG as ic}
                <option value={ic.id}>{ic.label} ({ic.section})</option>
              {/each}
            </select>
            <button type="button" class="act-btn hairline-all" onclick={addRow}>+ Add Row</button>
            <button type="button" class="act-btn hairline-all" onclick={addBarColumn}>+ Add Bar</button>
            <button type="button" class="act-btn hairline-all" disabled={barCount <= 1} onclick={removeLastBarColumn}>
              − Bar
            </button>
          </div>
        </header>

        <div class="orch-scroll">
          <!-- Aligned Column Headers -->
          <div
            class="orch-col-head hairline-b"
            style="grid-template-columns: 310px repeat({barCount}, minmax(148px, 1fr));"
          >
            <div class="sticky-track-head">Section · Instrument · Mix</div>
            {#each Array.from({ length: barCount }, (_, i) => i) as bIdx}
              <div class="bar-col-hdr" class:active-bar={isPlaying && beatState.bar === bIdx + 1}>
                Bar {bIdx + 1}
              </div>
            {/each}
          </div>

          <!-- Grouped Collapsible Sections -->
          {#each SECTIONS as sec}
            {@const secRows = rows.filter((r) => r.section === sec.id)}
            {#if secRows.length > 0}
              <div class="sec-group">
                <button
                  type="button"
                  class="sec-hdr hairline-b"
                  onclick={() =>
                    (collapsedSections = {
                      ...collapsedSections,
                      [sec.id]: !collapsedSections[sec.id]
                    })}
                >
                  <span class="sec-swatch" style="background: {sec.color};"></span>
                  <span class="sec-chev">{collapsedSections[sec.id] ? '▸' : '▾'}</span>
                  <strong class="sec-name">{sec.label}</strong>
                  <span class="sec-count">{secRows.length} {secRows.length === 1 ? 'part' : 'parts'}</span>
                </button>

                {#if !collapsedSections[sec.id]}
                  {#each secRows as row (row.id)}
                    {@const rmix = getRowMixer(row)}
                    {@const trKey = trackNameForRow(row)}
                    {@const flashNote = activeTrackFlash[trKey] || activeTrackFlash[row.instrument] || ''}
                    <div
                      class="orch-row hairline-b"
                      class:row-lit={Boolean(flashNote)}
                      style="grid-template-columns: 310px repeat({barCount}, minmax(148px, 1fr)); --sec-col: {sec.color};"
                    >
                      <div class="track-cell">
                        <span class="row-color-bar" style="background: {sec.color};"></span>
                        <div class="row-controls">
                          <div class="row-top-line">
                            <input
                              type="text"
                              class="row-name-inp"
                              value={row.name}
                              oninput={(e) => updateRowMeta(row.id, { name: (e.currentTarget as HTMLInputElement).value })}
                              aria-label="Row name"
                            />
                            {#if flashNote}
                              <span class="row-note-pop" style="border-color: {sec.color}; color: {sec.color};">
                                ♪ {flashNote}
                              </span>
                            {/if}
                            <button type="button" class="mini-ic" title="Move row up" onclick={() => moveRow(row.id, -1)}>↑</button>
                            <button type="button" class="mini-ic" title="Move row down" onclick={() => moveRow(row.id, 1)}>↓</button>
                            <button type="button" class="mini-ic del" title="Remove row" onclick={() => removeRow(row.id)}>×</button>
                          </div>
                          <div class="row-bot-line">
                            <select
                              class="mini-sel inner-fill"
                              value={row.instrument}
                              onchange={(e) => {
                                const inst = (e.currentTarget as HTMLSelectElement).value as OrchestraInstrument;
                                updateRowMeta(row.id, { instrument: inst });
                              }}
                              aria-label="Row instrument"
                            >
                              {#each INSTRUMENT_CATALOG as ic}
                                <option value={ic.id}>{ic.label}</option>
                              {/each}
                            </select>
                            <select
                              class="mini-sel inner-fill"
                              value={row.section}
                              onchange={(e) =>
                                updateRowMeta(row.id, {
                                  section: (e.currentTarget as HTMLSelectElement).value as PianoSectionId
                                })}
                              aria-label="Row section"
                            >
                              {#each SECTIONS as sOpt}
                                <option value={sOpt.id}>{sOpt.label}</option>
                              {/each}
                            </select>
                            <button
                              type="button"
                              class="ms-btn hairline-all"
                              class:muted={rmix.muted}
                              onclick={() => updateRowMixer(row, { muted: !rmix.muted })}
                              title="Mute row"
                            >
                              M
                            </button>
                            <button
                              type="button"
                              class="ms-btn hairline-all"
                              class:solo={rmix.solo}
                              onclick={() => updateRowMixer(row, { solo: !rmix.solo })}
                              title="Solo row"
                            >
                              S
                            </button>
                            <input
                              type="range"
                              min="0"
                              max="1.25"
                              step="0.05"
                              value={rmix.volume}
                              oninput={(e) =>
                                updateRowMixer(row, {
                                  volume: Number((e.currentTarget as HTMLInputElement).value)
                                })}
                              class="juno-slider row-vol"
                              title="Volume"
                            />
                          </div>
                        </div>
                      </div>

                      {#each Array.from({ length: barCount }, (_, i) => i) as bIdx}
                        <div
                          class="bar-cell"
                          class:active-bar={isPlaying && beatState.bar === bIdx + 1}
                          class:focused={focusedCell?.rowId === row.id && focusedCell?.barIdx === bIdx}
                        >
                          <input
                            type="text"
                            class="bar-inp"
                            value={row.bars[bIdx] ?? ''}
                            placeholder="rest"
                            onfocus={() => (focusedCell = { rowId: row.id, barIdx: bIdx })}
                            oninput={(e) => updateBarCell(row.id, bIdx, (e.currentTarget as HTMLInputElement).value)}
                            aria-label="{row.name} Bar {bIdx + 1}"
                          />
                        </div>
                      {/each}
                    </div>
                  {/each}
                {/if}
              </div>
            {/if}
          {/each}
        </div>
      </section>

      <!-- Optional Collapsible Raw Juno Sheet Drawer (Synced with Grid) -->
      {#if showRawSheet}
        <section class="raw-sheet-card aerogel-rain no-print">
          <div class="raw-head hairline-b">
            <span>Synced Juno Sheet Notation (Advanced)</span>
            <button type="button" class="mini-ic" onclick={() => (showRawSheet = false)}>Close</button>
          </div>
          <textarea
            class="sheet-editor inner-fill"
            bind:value={sheetCode}
            oninput={scheduleRawSheetSync}
            spellcheck="false"
            aria-label="Raw Juno Sheet Notation"
          ></textarea>
        </section>
      {/if}

      <!-- 2. Built-in Offline Sheet Music Engraving (MusicXML 4.0 -> Live SVG) -->
      {#if showSheetEngraver}
        <SheetMusicEngraver
          {musicxml}
          {title}
          parts={xmlParts}
          activePart={xmlPartFilter}
          {beatState}
          {isPlaying}
          onPartChange={(p) => {
            xmlPartFilter = p;
            void refreshMusicXml();
          }}
          onDownloadMusicXml={handleDownloadMusicXml}
          {onNotify}
        />
      {/if}

      <!-- 3. Floating Musical Note Pop-Out Canvas + Live Chord Strip + 2-Octave Keyboard -->
      <section class="keyboard-stage aerogel-rain no-print">
        <div class="popout-stage-wrap">
          <canvas class="twinkle-canvas" bind:this={twinkleCanvasEl} aria-hidden="true"></canvas>
          <div class="floating-chips-layer" aria-hidden="true">
            {#each floatingChips as chip (chip.id)}
              <span
                class="float-note-chip"
                style="left: {chip.leftPct}%; --chip-col: {chip.color || 'var(--accent)'};"
              >
                <span class="chip-glyph">{chip.glyph}</span>
                {#if chip.label}
                  <span class="chip-lbl">{chip.label}</span>
                {/if}
              </span>
            {/each}
          </div>
        </div>

        <!-- Live Note & Chord Display Strip -->
        <div class="kbd-bar hairline-t hairline-b">
          <div class="chord-readout">
            <span class="chord-badge hairline-all">{liveChordReadout.chord}</span>
            {#if liveChordReadout.notes.length > 0}
              <span class="chord-notes">{liveChordReadout.notes.join(' · ')}</span>
            {/if}
          </div>

          <div class="kbd-right">
            <span class="kbd-hint">Keys A–K play C4–C5</span>
            <div class="live-inst-pills">
              {#each INSTRUMENT_CATALOG as inst}
                <button
                  type="button"
                  class="inst-pill hairline-all"
                  class:active={liveInstrument === inst.id}
                  onclick={() => previewInstrument(inst.id, inst.sampleNote)}
                >
                  {inst.label}
                </button>
              {/each}
            </div>
          </div>
        </div>

        <div class="piano-keys" role="group" aria-label="Playable 2-octave keyboard">
          {#each WHITE_KEYS as wk}
            <div class="key-slot">
              <button
                type="button"
                class="white-key"
                class:pressed={Boolean(activeMidiKeys[wk.midi])}
                onpointerdown={() => playKeyNote(wk.note, wk.midi)}
              >
                {#if wk.keyHint}
                  <span class="k-hint">{wk.keyHint}</span>
                {/if}
                <span class="k-lbl">{wk.note}</span>
              </button>
              {#if wk.sharp}
                <button
                  type="button"
                  class="black-key"
                  class:pressed={Boolean(activeMidiKeys[wk.sharp.midi])}
                  onpointerdown={(e) => {
                    e.stopPropagation();
                    if (wk.sharp) playKeyNote(wk.sharp.note, wk.sharp.midi);
                  }}
                >
                  {#if wk.sharp.keyHint}
                    <span class="bk-hint">{wk.sharp.keyHint}</span>
                  {/if}
                </button>
              {/if}
            </div>
          {/each}
        </div>
      </section>
    </div>

    <!-- Interactive Built-in Manual Drawer -->
    {#if showManual}
      <aside class="manual-drawer aerogel-rain no-print">
        <div class="manual-head hairline-b">
          <strong class="font-juno-serif">Juno Orchestra Guide</strong>
          <button type="button" class="mini-ic" onclick={() => (showManual = false)}>Close</button>
        </div>
        <div class="manual-body">
          <h4>1. Row-by-Row Orchestration</h4>
          <p class="man-p">
            Each instrument sits in its own horizontal row grouped under <strong>Keys</strong>,
            <strong>Strings</strong>, <strong>Woodwinds</strong>, <strong>Brass</strong>, or
            <strong>Percussion</strong>. Type notes directly in any bar cell:
          </p>
          <ul class="man-list">
            <li><code>C4 E4 G4 C5</code> — 4 quarter-note beats in a 4/4 bar</li>
            <li><code>C4:2 G4:2</code> — half notes (2 beats each)</li>
            <li><code>[C4 E4 G4]:2</code> — play a chord simultaneously</li>
            <li><code>~</code> sustain previous note · <code>-</code> rest · <code>tri(C4 D4 E4)</code> triplet</li>
          </ul>

          <h4>2. Offline Sheet Music (MusicXML 4.0)</h4>
          <p class="man-p">
            Click <strong>🎼 Sheet Music</strong> to engrave crisp SVG sheet music offline right inside Juno—with
            orchestral brackets, part filtering, zoom, live playback cursor, and 1-click <code>.musicxml</code> export
            for MuseScore Studio.
          </p>

          <h4>3. Click to Preview Every Voice</h4>
          <div class="man-inst-list">
            {#each INSTRUMENT_CATALOG as ic}
              <button
                type="button"
                class="man-inst-btn hairline-all"
                onclick={() => previewInstrument(ic.id, ic.sampleNote)}
              >
                <strong>▶ {ic.label}</strong>
                <span>{ic.desc}</span>
              </button>
            {/each}
          </div>
        </div>
      </aside>
    {/if}
  </div>
</div>

<style>
  .piano-shell {
    height: calc(100vh - 96px);
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 8px 14px 12px;
    overflow: hidden;
  }
  .piano-topbar {
    border-radius: 16px;
    padding: 8px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    flex-shrink: 0;
  }
  .tb-left,
  .tb-right {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
  }
  .title-inp {
    width: 190px;
    padding: 6px 10px;
    border-radius: 10px;
    font-size: 13.5px;
    color: var(--ink);
  }
  .run-btn {
    padding: 6px 14px;
    border-radius: 11px;
    background: var(--brand);
    color: var(--brand-ink);
    font-size: 12.5px;
    font-weight: 600;
  }
  .stop-btn,
  .act-btn,
  .pill-toggle {
    padding: 6px 10px;
    border-radius: 10px;
    font-size: 12px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .stop-btn:not(:disabled) {
    color: var(--danger-soft, #fca5a5);
  }
  .pill-toggle.on,
  .act-btn.on {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .bpm-ctrl {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 10px;
    font-size: 11.5px;
    background: rgba(var(--bg-rgb), 0.22);
  }
  .bpm-slider {
    width: 72px;
  }
  .ts-sel,
  .add-inst-sel {
    padding: 5px 8px;
    border-radius: 10px;
    font-size: 12px;
    color: var(--ink);
  }
  .beat-pill {
    padding: 5px 10px;
    border-radius: 10px;
    font-size: 11.5px;
    font-variant-numeric: tabular-nums;
    background: rgba(var(--bg-rgb), 0.28);
    color: var(--accent);
    transition: transform 0.1s ease;
  }
  .beat-pill.pulse {
    transform: scale(1.05);
    color: var(--ink);
  }

  .piano-body {
    flex: 1;
    min-height: 0;
    display: flex;
    gap: 10px;
    overflow: hidden;
  }
  .comp-rail {
    width: 215px;
    flex-shrink: 0;
    border-radius: 18px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow-y: auto;
  }
  .rail-sec {
    display: flex;
    flex-direction: column;
    gap: 7px;
    padding-top: 8px;
  }
  .rail-sec:first-child {
    padding-top: 0;
  }
  .rail-label {
    font-size: 10.5px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--muted);
  }
  .rail-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .comp-row {
    display: flex;
    align-items: center;
    gap: 4px;
    border-radius: 10px;
    padding: 4px 6px;
    background: rgba(var(--bg-rgb), 0.2);
  }
  .comp-row.active {
    background: rgba(var(--accent-rgb), 0.18);
  }
  .comp-open {
    flex: 1;
    text-align: left;
    display: flex;
    flex-direction: column;
    font-size: 12px;
    color: var(--ink);
  }
  .comp-open small,
  .tpl-card small {
    font-size: 10.5px;
    color: var(--muted);
  }
  .del-x {
    padding: 2px 6px;
    color: var(--muted);
    font-size: 14px;
  }
  .tpl-card {
    text-align: left;
    padding: 7px 9px;
    border-radius: 10px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 12px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.18);
  }
  .quick-tokens {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }
  .qtok {
    padding: 3px 7px;
    border-radius: 8px;
    font-size: 11px;
    font-family: ui-monospace, Consolas, monospace;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .empty-hint {
    font-size: 11.5px;
    color: var(--muted);
    margin: 0;
  }

  .studio-main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 10px;
    overflow-y: auto;
    padding-right: 2px;
  }

  /* Row-by-Row Orchestration Grid */
  .orch-grid-card {
    border-radius: 18px;
    overflow: hidden;
    flex-shrink: 0;
  }
  .grid-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    padding: 10px 14px;
  }
  .grid-head-left,
  .grid-head-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .meta-pill {
    font-size: 11px;
    padding: 3px 9px;
    border-radius: 999px;
    color: var(--accent);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .orch-scroll {
    overflow-x: auto;
    max-height: 360px;
    overflow-y: auto;
  }
  .orch-col-head {
    display: grid;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.28);
  }
  .sticky-track-head {
    padding: 7px 12px;
  }
  .bar-col-hdr {
    padding: 7px 10px;
    border-left: 1px solid rgba(var(--accent-rgb), 0.14);
    text-align: center;
  }
  .bar-col-hdr.active-bar {
    background: rgba(var(--accent-rgb), 0.22);
    color: var(--ink);
  }
  .sec-hdr {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px;
    font-size: 11.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.2);
    text-align: left;
  }
  .sec-swatch {
    width: 10px;
    height: 10px;
    border-radius: 3px;
    flex-shrink: 0;
  }
  .sec-chev {
    color: var(--muted);
    width: 12px;
  }
  .sec-name {
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .sec-count {
    font-size: 11px;
    color: var(--muted);
  }
  .orch-row {
    display: grid;
    align-items: stretch;
    transition: background 0.14s ease;
  }
  .orch-row.row-lit {
    background: rgba(var(--accent-rgb), 0.12);
  }
  .track-cell {
    display: flex;
    align-items: stretch;
    padding: 6px 8px 6px 0;
    gap: 8px;
  }
  .row-color-bar {
    width: 4px;
    border-radius: 0 3px 3px 0;
    flex-shrink: 0;
  }
  .row-controls {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .row-top-line,
  .row-bot-line {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .row-name-inp {
    flex: 1;
    min-width: 72px;
    background: transparent;
    border: none;
    color: var(--ink);
    font-size: 12.5px;
    font-weight: 600;
    padding: 2px 4px;
    border-radius: 6px;
  }
  .row-name-inp:focus {
    outline: 1px solid var(--accent);
    background: rgba(var(--bg-rgb), 0.25);
  }
  .row-note-pop {
    font-size: 10.5px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    border: 1px solid currentColor;
    animation: popUp 0.28s ease-out;
  }
  .mini-sel {
    font-size: 11px;
    padding: 2px 5px;
    border-radius: 6px;
    color: var(--ink);
    max-width: 84px;
  }
  .mini-ic {
    padding: 2px 6px;
    border-radius: 6px;
    font-size: 11px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.22);
  }
  .mini-ic.del:hover {
    color: var(--danger-soft, #fca5a5);
  }
  .ms-btn {
    width: 22px;
    height: 22px;
    border-radius: 6px;
    font-size: 10.5px;
    font-weight: 700;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
  }
  .ms-btn.muted {
    background: rgba(239, 68, 68, 0.26);
    color: var(--danger-soft, #fca5a5);
  }
  .ms-btn.solo {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .row-vol {
    width: 52px;
  }
  .bar-cell {
    border-left: 1px solid rgba(var(--accent-rgb), 0.14);
    padding: 6px;
    display: flex;
    align-items: center;
  }
  .bar-cell.active-bar {
    background: rgba(var(--accent-rgb), 0.16);
  }
  .bar-cell.focused {
    box-shadow: inset 0 0 0 1.5px var(--accent);
  }
  .bar-inp {
    width: 100%;
    padding: 6px 8px;
    border-radius: 8px;
    border: 1px solid rgba(var(--accent-rgb), 0.16);
    background: rgba(var(--bg-rgb), 0.22);
    color: var(--ink);
    font-family: ui-monospace, Consolas, monospace;
    font-size: 12px;
  }
  .bar-inp::placeholder {
    color: var(--muted);
    opacity: 0.45;
  }

  /* Raw Sheet Drawer */
  .raw-sheet-card {
    border-radius: 16px;
    overflow: hidden;
    flex-shrink: 0;
  }
  .raw-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 7px 12px;
    font-size: 12px;
    color: var(--muted);
  }
  .sheet-editor {
    width: 100%;
    min-height: 120px;
    padding: 10px 12px;
    border: none;
    resize: vertical;
    font-family: ui-monospace, Consolas, monospace;
    font-size: 12px;
    color: var(--ink);
  }

  /* Floating Musical Note Pop-Out Canvas + Keyboard */
  .keyboard-stage {
    border-radius: 18px;
    overflow: hidden;
    flex-shrink: 0;
  }
  .popout-stage-wrap {
    position: relative;
    height: 112px;
    overflow: hidden;
  }
  .twinkle-canvas {
    width: 100%;
    height: 112px;
    display: block;
  }
  .floating-chips-layer {
    position: absolute;
    inset: 0;
    pointer-events: none;
    overflow: hidden;
  }
  .float-note-chip {
    position: absolute;
    bottom: 8px;
    transform: translateX(-50%);
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid var(--chip-col, var(--accent));
    background: rgba(var(--panel-rgb), 0.88);
    color: var(--ink);
    font-size: 11px;
    font-weight: 700;
    animation: noteSpringRise 0.86s cubic-bezier(0.22, 1, 0.36, 1) forwards;
  }
  .chip-glyph {
    font-size: 15px;
    color: var(--chip-col, var(--accent));
  }
  .chip-lbl {
    font-family: ui-monospace, Consolas, monospace;
  }
  @keyframes noteSpringRise {
    0% {
      opacity: 0;
      transform: translate(-50%, 10px) scale(0.75);
    }
    20% {
      opacity: 1;
      transform: translate(-50%, -18px) scale(1.08);
    }
    100% {
      opacity: 0;
      transform: translate(-50%, -74px) scale(0.92);
    }
  }
  @keyframes popUp {
    from {
      transform: translateY(4px) scale(0.9);
      opacity: 0.4;
    }
    to {
      transform: translateY(0) scale(1);
      opacity: 1;
    }
  }

  .kbd-bar {
    padding: 7px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }
  .chord-readout {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .chord-badge {
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    color: var(--accent);
    background: rgba(var(--bg-rgb), 0.32);
  }
  .chord-notes {
    font-family: ui-monospace, Consolas, monospace;
    font-size: 11.5px;
    color: var(--muted);
  }
  .kbd-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .kbd-hint {
    font-size: 11px;
    color: var(--muted);
  }
  .live-inst-pills {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
  }
  .inst-pill {
    padding: 3px 8px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.22);
  }
  .inst-pill.active {
    background: var(--brand);
    color: var(--brand-ink);
  }

  .piano-keys {
    display: flex;
    height: 114px;
    padding: 6px 10px 10px;
    gap: 2px;
    user-select: none;
  }
  .key-slot {
    flex: 1;
    position: relative;
    display: flex;
  }
  .white-key {
    flex: 1;
    border-radius: 0 0 8px 8px;
    background: rgba(248, 250, 252, 0.94);
    border: 1px solid rgba(15, 23, 42, 0.28);
    color: #0f172a;
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    align-items: center;
    padding-bottom: 6px;
    gap: 2px;
    transition: transform 0.06s ease, background 0.1s ease;
  }
  .white-key.pressed {
    background: var(--brand);
    color: var(--brand-ink);
    transform: translateY(2px);
  }
  .k-hint {
    font-size: 10px;
    font-weight: 700;
    color: #0f172a;
    opacity: 0.72;
  }
  .white-key.pressed .k-hint {
    color: var(--brand-ink);
    opacity: 0.92;
  }
  .k-lbl {
    font-size: 9.5px;
    opacity: 0.75;
  }
  .black-key {
    position: absolute;
    top: 0;
    right: -32%;
    width: 64%;
    height: 62%;
    z-index: 3;
    border-radius: 0 0 6px 6px;
    background: #0f172a;
    border: 1px solid rgba(255, 255, 255, 0.22);
    color: #e2e8f0;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    padding-bottom: 5px;
    font-size: 9.5px;
  }
  .black-key.pressed {
    background: var(--brand);
    color: var(--brand-ink);
    transform: translateY(2px);
  }

  /* Built-in Manual Drawer */
  .manual-drawer {
    width: 290px;
    flex-shrink: 0;
    border-radius: 18px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .manual-head {
    padding: 10px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .manual-body {
    padding: 12px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 10px;
    font-size: 12px;
  }
  .manual-body h4 {
    margin: 4px 0 0;
    font-size: 12.5px;
    color: var(--accent);
  }
  .man-p {
    margin: 0;
    line-height: 1.45;
    color: var(--muted);
  }
  .man-list {
    margin: 0;
    padding-left: 16px;
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: var(--ink);
  }
  .man-inst-list {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .man-inst-btn {
    text-align: left;
    padding: 6px 8px;
    border-radius: 9px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.22);
  }
  .man-inst-btn span {
    font-size: 10.5px;
    color: var(--muted);
  }

  @media (max-width: 1024px) {
    .comp-rail {
      display: none;
    }
  }
</style>

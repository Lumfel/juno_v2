/**
 * Offline Web Audio Chord Voicing Player & Songwriting Theory Helpers (plain TS, OUTSIDE Svelte $state).
 *
 * - Tap any inline `[Chord]` tag (`C`, `Am`, `Fmaj7`, `G7`, `Dsus4`, `C/G`, `F#m7`, etc.) to hear a warm
 *   strummed triad/seventh voicing via Web Audio.
 * - Transpose chords & keys cleanly by +/- semitones.
 * - Pure-algorithm syllable counting and end-rhyme grouping for instant Songwriting Mode feedback.
 * - Registers with `engineScheduler` so switching tabs or exiting Juno stops & suspends audio immediately.
 */

import { engineScheduler } from '../engineScheduler';

const SHARP_NOTES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'] as const;
const FLAT_TO_SHARP: Record<string, number> = {
  C: 0,
  'B#': 0,
  'C#': 1,
  Db: 1,
  D: 2,
  'D#': 3,
  Eb: 3,
  E: 4,
  Fb: 4,
  F: 5,
  'E#': 5,
  'F#': 6,
  Gb: 6,
  G: 7,
  'G#': 8,
  Ab: 8,
  A: 9,
  'A#': 10,
  Bb: 10,
  B: 11,
  Cb: 11
};

const CHORD_RE = /^([A-G](?:#|b)?)(.*?)(?:\/([A-G](?:#|b)?))?$/;

export function parseChordVoicing(symbol: string): number[] {
  const m = CHORD_RE.exec(symbol.trim());
  if (!m) return [60, 64, 67];
  const rootPc = FLAT_TO_SHARP[m[1]] ?? 0;
  const qual = (m[2] || '').trim();
  const bassPc = m[3] ? FLAT_TO_SHARP[m[3]] : undefined;
  const rootMidi = 48 + rootPc; // C3..B3

  let intervals = [0, 4, 7]; // major triad default
  const low = qual.toLowerCase();
  if (low.startsWith('maj7') || low === 'm7+' || qual.startsWith('M7')) {
    intervals = [0, 4, 7, 11];
  } else if (low.startsWith('m7b5') || low.startsWith('ø')) {
    intervals = [0, 3, 6, 10];
  } else if (low.startsWith('dim7')) {
    intervals = [0, 3, 6, 9];
  } else if (low.startsWith('dim')) {
    intervals = [0, 3, 6];
  } else if (low.startsWith('aug') || low.startsWith('+')) {
    intervals = [0, 4, 8];
  } else if (low.startsWith('m9')) {
    intervals = [0, 3, 7, 10, 14];
  } else if (low.startsWith('m7') || low.startsWith('min7')) {
    intervals = [0, 3, 7, 10];
  } else if (low.startsWith('m6')) {
    intervals = [0, 3, 7, 9];
  } else if ((low.startsWith('m') && !low.startsWith('maj')) || low.startsWith('min')) {
    intervals = [0, 3, 7];
  } else if (low.startsWith('sus2')) {
    intervals = [0, 2, 7];
  } else if (low.startsWith('sus4') || low === 'sus') {
    intervals = [0, 5, 7];
  } else if (low.startsWith('add9')) {
    intervals = [0, 4, 7, 14];
  } else if (low.startsWith('9')) {
    intervals = [0, 4, 7, 10, 14];
  } else if (low.startsWith('7')) {
    intervals = [0, 4, 7, 10];
  } else if (low.startsWith('6')) {
    intervals = [0, 4, 7, 9];
  } else if (low === '5') {
    intervals = [0, 7, 12];
  }

  const notes = intervals.map((iv) => rootMidi + iv);
  if (bassPc !== undefined) {
    notes.unshift(36 + bassPc);
  }
  return notes;
}

export function transposeChordSymbol(symbol: string, semitones: number): string {
  const shift = ((semitones % 12) + 12) % 12;
  if (shift === 0) return symbol;
  const m = CHORD_RE.exec(symbol.trim());
  if (!m) return symbol;
  const rootPc = FLAT_TO_SHARP[m[1]];
  if (rootPc === undefined) return symbol;
  const nextRoot = SHARP_NOTES[(rootPc + shift) % 12];
  const qual = m[2] || '';
  if (m[3] && FLAT_TO_SHARP[m[3]] !== undefined) {
    const nextBass = SHARP_NOTES[(FLAT_TO_SHARP[m[3]] + shift) % 12];
    return `${nextRoot}${qual}/${nextBass}`;
  }
  return `${nextRoot}${qual}`;
}

export function transposeLineChords(lineText: string, semitones: number): string {
  return (lineText || '').replace(/\[([^\]]+)\]/g, (_full, inner: string) => {
    return `[${transposeChordSymbol(inner, semitones)}]`;
  });
}

export interface LyricChordToken {
  chord: string;
  lyric: string;
}

/** Split `[C]Stars align [G]above` into cleanly aligned chord-above-lyric segments. */
export function parseChordsOverLyrics(lineText: string): LyricChordToken[] {
  const src = lineText || '';
  const regex = /\[([^\]]+)\]/g;
  const out: LyricChordToken[] = [];
  let lastIdx = 0;
  let pendingChord = '';
  let m: RegExpExecArray | null;
  while ((m = regex.exec(src)) !== null) {
    const before = src.slice(lastIdx, m.index);
    if (before || pendingChord) {
      out.push({ chord: pendingChord, lyric: before });
    }
    pendingChord = m[1].trim();
    lastIdx = regex.lastIndex;
  }
  const tail = src.slice(lastIdx);
  if (tail || pendingChord || out.length === 0) {
    out.push({ chord: pendingChord, lyric: tail });
  }
  return out;
}

export function countSyllablesInLine(lineText: string): number {
  const plain = (lineText || '').replace(/\[[^\]]+\]/g, '');
  const words = plain.match(/[A-Za-z']+/g) || [];
  let total = 0;
  for (const raw of words) {
    let w = raw.toLowerCase().replace(/[^a-z]/g, '');
    if (!w) continue;
    if (w.length <= 3) {
      total += 1;
      continue;
    }
    w = w.replace(/(?:[^laeiouy]es|ed|[^laeiouy]e)$/, '').replace(/^y/, '');
    const groups = w.match(/[aeiouy]+/g);
    total += Math.max(1, groups ? groups.length : 1);
  }
  return total;
}

export function endRhymeKey(lineText: string): string {
  const plain = (lineText || '').replace(/\[[^\]]+\]/g, '');
  const words = plain.match(/[A-Za-z]+/g);
  if (!words || !words.length) return '';
  let w = words[words.length - 1].toLowerCase();
  if (w.length > 3 && w.endsWith('e') && !/[aeiouy]/.test(w[w.length - 2])) {
    w = w.slice(0, -1);
  }
  const m = w.match(/[aeiouy][^aeiouy]*$/);
  return m ? m[0] : w.slice(-2);
}

export interface ProgressionPreset {
  id: string;
  label: string;
  roman: string[];
}

export const KEY_PROGRESSIONS: ProgressionPreset[] = [
  { id: 'pop', label: 'I–V–vi–IV', roman: ['I', 'V', 'vi', 'IV'] },
  { id: 'axis', label: 'vi–IV–I–V', roman: ['vi', 'IV', 'I', 'V'] },
  { id: 'jazz', label: 'ii–V–I', roman: ['ii', 'V', 'I'] },
  { id: 'blues', label: 'I–IV–V', roman: ['I', 'IV', 'V'] },
  { id: 'fifties', label: 'I–vi–IV–V', roman: ['I', 'vi', 'IV', 'V'] },
  { id: 'minor_anthem', label: 'i–VI–III–VII', roman: ['i', 'VI', 'III', 'VII'] }
];

const ROMAN_INTERVAL: Record<string, { semi: number; minor: boolean }> = {
  I: { semi: 0, minor: false },
  i: { semi: 0, minor: true },
  II: { semi: 2, minor: false },
  ii: { semi: 2, minor: true },
  III: { semi: 3, minor: false },
  iii: { semi: 4, minor: true },
  IV: { semi: 5, minor: false },
  iv: { semi: 5, minor: true },
  V: { semi: 7, minor: false },
  v: { semi: 7, minor: true },
  VI: { semi: 8, minor: false },
  vi: { semi: 9, minor: true },
  VII: { semi: 10, minor: false },
  vii: { semi: 11, minor: true }
};

/** Realize a Roman-numeral progression (`['I', 'V', 'vi', 'IV']`) in any key (`C`, `G`, `Am`, `F#`, `Bb`). */
export function buildProgressionForKey(keySig: string, roman: string[]): string[] {
  const m = /^([A-G](?:#|b)?)(m)?/i.exec((keySig || 'C').trim());
  const rootName = m ? m[1][0].toUpperCase() + (m[1][1] || '') : 'C';
  const rootPc = FLAT_TO_SHARP[rootName] ?? 0;
  return roman.map((deg) => {
    const spec = ROMAN_INTERVAL[deg] ?? { semi: 0, minor: false };
    const note = SHARP_NOTES[(rootPc + spec.semi) % 12];
    return spec.minor ? `${note}m` : note;
  });
}

/** Format a song cleanly into standard offline ChordPro (`.cho`) text. */
export function formatChordPro(song: {
  title: string;
  artist: string;
  key_sig: string;
  bpm: number;
  capo: number;
  sections: Array<{
    label: string;
    lines: Array<{ text: string; alternates: string[]; active_alt: number }>;
  }>;
}): string {
  const out: string[] = [];
  out.push(`{title: ${(song.title || 'Untitled Song').trim()}}`);
  if (song.artist?.trim()) out.push(`{artist: ${song.artist.trim()}}`);
  out.push(`{key: ${(song.key_sig || 'C').trim()}}`);
  out.push(`{tempo: ${Math.max(40, Math.min(240, Math.round(song.bpm || 92)))}}`);
  if ((song.capo || 0) > 0) out.push(`{capo: ${Math.round(song.capo)}}`);
  out.push('');

  for (const sec of song.sections) {
    const lbl = (sec.label || 'Section').trim();
    const low = lbl.toLowerCase();
    const isChorus = low.includes('chorus') && !low.includes('pre');
    const isVerse = low.includes('verse');
    const isBridge = low.includes('bridge');
    if (isChorus) out.push(`{start_of_chorus: ${lbl}}`);
    else if (isVerse) out.push(`{start_of_verse: ${lbl}}`);
    else if (isBridge) out.push(`{start_of_bridge: ${lbl}}`);
    else out.push(`{comment: ${lbl}}`);

    for (const ln of sec.lines) {
      const txt =
        ln.active_alt >= 0 && ln.active_alt < ln.alternates.length
          ? ln.alternates[ln.active_alt]
          : ln.text;
      out.push(txt || '');
    }

    if (isChorus) out.push('{end_of_chorus}');
    else if (isVerse) out.push('{end_of_verse}');
    else if (isBridge) out.push('{end_of_bridge}');
    out.push('');
  }
  return out.join('\n').trimEnd() + '\n';
}

export interface ParsedChordProSong {
  title: string;
  artist: string;
  key_sig: string;
  bpm: number;
  capo: number;
  sections: Array<{
    id: string;
    label: string;
    color: string;
    collapsed: boolean;
    lines: Array<{ id: string; text: string; alternates: string[]; active_alt: number }>;
  }>;
}

function sectionColorForLabel(label: string): string {
  const low = label.toLowerCase();
  if (low.includes('pre-chorus') || low.includes('pre chorus')) return '#34d399';
  if (low.includes('chorus')) return '#f59e0b';
  if (low.includes('bridge')) return '#a78bfa';
  if (low.includes('outro') || low.includes('ending')) return '#fb7185';
  return '#38bdf8';
}

/** Parse a standard offline ChordPro (`.cho`) file into Juno Songwriting sections. */
export function parseChordPro(raw: string, fallbackTitle = 'Imported Song'): ParsedChordProSong {
  const lines = (raw || '').replace(/\r\n?/g, '\n').split('\n');
  let title = fallbackTitle;
  let artist = '';
  let keySig = 'C';
  let bpm = 92;
  let capo = 0;

  const stamp = Date.now().toString(36);
  const sections: ParsedChordProSong['sections'] = [];
  let current: ParsedChordProSong['sections'][number] | null = null;
  let secCounter = 0;

  const startSection = (label: string) => {
    secCounter += 1;
    const cleanLbl = label.trim() || `Section ${secCounter}`;
    const secId = `sec_cho_${stamp}_${secCounter}`;
    current = {
      id: secId,
      label: cleanLbl,
      color: sectionColorForLabel(cleanLbl),
      collapsed: false,
      lines: []
    };
    sections.push(current);
  };

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();
    if (trimmed.startsWith('#')) continue;

    const dirMatch = /^\{([^}:]+?)(?::\s*(.*?))?\}$/.exec(trimmed);
    if (dirMatch) {
      const cmd = dirMatch[1].trim().toLowerCase();
      const val = (dirMatch[2] || '').trim();
      if (cmd === 'title' || cmd === 't') {
        if (val) title = val;
      } else if (cmd === 'artist' || cmd === 'subtitle' || cmd === 'st') {
        if (val) artist = val;
      } else if (cmd === 'key') {
        if (val) keySig = val;
      } else if (cmd === 'tempo' || cmd === 'bpm') {
        const parsed = parseInt(val, 10);
        if (Number.isFinite(parsed)) bpm = Math.max(40, Math.min(240, parsed));
      } else if (cmd === 'capo') {
        const parsed = parseInt(val, 10);
        if (Number.isFinite(parsed)) capo = Math.max(0, Math.min(12, parsed));
      } else if (cmd === 'start_of_verse' || cmd === 'sov') {
        startSection(val || 'Verse');
      } else if (cmd === 'start_of_chorus' || cmd === 'soc') {
        startSection(val || 'Chorus');
      } else if (cmd === 'start_of_bridge' || cmd === 'sob') {
        startSection(val || 'Bridge');
      } else if (cmd === 'comment' || cmd === 'c' || cmd === 'comment_italic' || cmd === 'ci') {
        if (val) startSection(val);
      } else if (
        cmd === 'end_of_verse' ||
        cmd === 'eov' ||
        cmd === 'end_of_chorus' ||
        cmd === 'eoc' ||
        cmd === 'end_of_bridge' ||
        cmd === 'eob'
      ) {
        current = null;
      }
      continue;
    }

    if (!trimmed) {
      continue;
    }

    if (!current) {
      startSection(sections.length === 0 ? 'Verse 1' : `Section ${sections.length + 1}`);
    }
    const target = current!;
    target.lines.push({
      id: `${target.id}_ln_${target.lines.length + 1}`,
      text: rawLine.trimEnd(),
      alternates: [],
      active_alt: -1
    });
  }

  const nonEmptySections = sections.filter((s) => s.lines.length > 0);
  if (nonEmptySections.length === 0) {
    nonEmptySections.push({
      id: `sec_cho_${stamp}_1`,
      label: 'Verse 1',
      color: '#38bdf8',
      collapsed: false,
      lines: [{ id: `sec_cho_${stamp}_1_ln_1`, text: `[${keySig}]`, alternates: [], active_alt: -1 }]
    });
  }

  return {
    title,
    artist,
    key_sig: keySig,
    bpm,
    capo,
    sections: nonEmptySections
  };
}

export class ChordSynth {
  private ctx: AudioContext | null = null;
  private activeOscs = new Set<OscillatorNode>();
  private destroyed = false;
  private unregStopper: (() => void) | null = null;

  // Drift-free Web Audio lookahead schedulers (AudioContext.currentTime)
  private metroTimer: ReturnType<typeof setInterval> | null = null;
  private metroNextTime = 0;
  private metroBeatIdx = 0;
  private metroUiTimers = new Set<ReturnType<typeof setTimeout>>();

  private loopTimer: ReturnType<typeof setInterval> | null = null;
  private loopNextTime = 0;
  private loopStepIdx = 0;
  private loopUiTimers = new Set<ReturnType<typeof setTimeout>>();

  private readonly LOOKAHEAD_MS = 25;
  private readonly SCHEDULE_AHEAD_SEC = 0.12;

  constructor() {
    this.unregStopper = engineScheduler.registerAudioStopper(() => this.stop());
  }

  private ensureContext(): AudioContext | null {
    if (this.destroyed || typeof window === 'undefined') return null;
    if (!this.ctx) {
      const AC =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  playChord(symbol: string): void {
    this.playChordAt(symbol);
  }

  playChordAt(symbol: string, when?: number): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const midis = parseChordVoicing(symbol);
    const now = when !== undefined ? Math.max(ctx.currentTime + 0.002, when) : ctx.currentTime + 0.005;

    midis.forEach((midi, idx) => {
      const freq = 440 * Math.pow(2, (midi - 69) / 12);
      const t0 = now + idx * 0.028; // gentle acoustic guitar/piano roll
      const osc = ctx.createOscillator();
      const osc2 = ctx.createOscillator();
      const filter = ctx.createBiquadFilter();
      const gain = ctx.createGain();

      osc.type = 'triangle';
      osc.frequency.setValueAtTime(freq, t0);
      osc2.type = 'sine';
      osc2.frequency.setValueAtTime(freq * 2, t0);

      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(2400, t0);
      filter.frequency.exponentialRampToValueAtTime(620, t0 + 1.15);

      const amp = 0.16 / Math.sqrt(Math.max(1, midis.length));
      gain.gain.setValueAtTime(0.0001, t0);
      gain.gain.linearRampToValueAtTime(amp, t0 + 0.014);
      gain.gain.exponentialRampToValueAtTime(0.0004, t0 + 1.35);

      osc.connect(filter);
      osc2.connect(filter);
      filter.connect(gain);
      gain.connect(ctx.destination);

      this.activeOscs.add(osc);
      this.activeOscs.add(osc2);
      osc.onended = () => {
        this.activeOscs.delete(osc);
        try {
          osc.disconnect();
          filter.disconnect();
          gain.disconnect();
        } catch {
          // ignore
        }
      };
      osc2.onended = () => {
        this.activeOscs.delete(osc2);
        try {
          osc2.disconnect();
        } catch {
          // ignore
        }
      };

      osc.start(t0);
      osc2.start(t0);
      osc.stop(t0 + 1.4);
      osc2.stop(t0 + 1.4);
    });
  }

  /** Crisp Web Audio metronome woodblock click (accented downbeat on Beat 1). */
  playMetronomeClick(accent: boolean): void {
    this.playMetronomeClickAt(accent);
  }

  playMetronomeClickAt(accent: boolean, when?: number): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = when !== undefined ? Math.max(ctx.currentTime + 0.002, when) : ctx.currentTime + 0.004;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = accent ? 'triangle' : 'sine';
    osc.frequency.setValueAtTime(accent ? 1240 : 820, now);
    osc.frequency.exponentialRampToValueAtTime(accent ? 540 : 420, now + 0.032);

    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.linearRampToValueAtTime(accent ? 0.24 : 0.13, now + 0.003);
    gain.gain.exponentialRampToValueAtTime(0.0004, now + 0.048);

    osc.connect(gain);
    gain.connect(ctx.destination);
    this.activeOscs.add(osc);
    osc.onended = () => {
      this.activeOscs.delete(osc);
      try {
        osc.disconnect();
        gain.disconnect();
      } catch {
        // ignore
      }
    };
    osc.start(now);
    osc.stop(now + 0.055);
  }

  /** Drift-free Web Audio lookahead metronome scheduled directly on `AudioContext.currentTime`. */
  startMetronome(getBpm: () => number, onBeat: (beat: number) => void): void {
    this.stopMetronome();
    const ctx = this.ensureContext();
    if (!ctx) return;

    this.metroBeatIdx = 0;
    this.metroNextTime = ctx.currentTime + 0.02;

    const tick = () => {
      if (this.destroyed || !this.ctx || !this.metroTimer) return;
      const safeBpm = Math.max(40, Math.min(240, Math.round(getBpm() || 92)));
      const secPerBeat = 60 / safeBpm;

      while (this.metroNextTime < this.ctx.currentTime + this.SCHEDULE_AHEAD_SEC) {
        const beatNum = (this.metroBeatIdx % 4) + 1;
        const scheduledAt = this.metroNextTime;
        this.playMetronomeClickAt(beatNum === 1, scheduledAt);

        const delayMs = Math.max(0, Math.round((scheduledAt - this.ctx.currentTime) * 1000));
        const uiTimer = setTimeout(() => {
          this.metroUiTimers.delete(uiTimer);
          if (!this.destroyed && this.metroTimer) onBeat(beatNum);
        }, delayMs);
        this.metroUiTimers.add(uiTimer);

        this.metroBeatIdx += 1;
        this.metroNextTime += secPerBeat;
      }
    };

    this.metroTimer = setInterval(tick, this.LOOKAHEAD_MS);
    tick();
  }

  stopMetronome(): void {
    if (this.metroTimer) {
      clearInterval(this.metroTimer);
      this.metroTimer = null;
    }
    for (const t of this.metroUiTimers) clearTimeout(t);
    this.metroUiTimers.clear();
  }

  /** Drift-free Web Audio lookahead chord loop (2 beats per chord) scheduled on `AudioContext.currentTime`. */
  startChordLoop(
    getBpm: () => number,
    getChordAtStep: (step: number) => string | null,
    onChord: (sym: string) => void
  ): void {
    this.stopChordLoop();
    const ctx = this.ensureContext();
    if (!ctx) return;

    this.loopStepIdx = 0;
    this.loopNextTime = ctx.currentTime + 0.02;

    const tick = () => {
      if (this.destroyed || !this.ctx || !this.loopTimer) return;
      const safeBpm = Math.max(40, Math.min(240, Math.round(getBpm() || 92)));
      const secPerChord = (60 / safeBpm) * 2; // 2 beats per chord

      while (this.loopNextTime < this.ctx.currentTime + this.SCHEDULE_AHEAD_SEC) {
        const sym = getChordAtStep(this.loopStepIdx);
        if (!sym) {
          this.stopChordLoop();
          return;
        }
        const scheduledAt = this.loopNextTime;
        this.playChordAt(sym, scheduledAt);

        const delayMs = Math.max(0, Math.round((scheduledAt - this.ctx.currentTime) * 1000));
        const uiTimer = setTimeout(() => {
          this.loopUiTimers.delete(uiTimer);
          if (!this.destroyed && this.loopTimer) onChord(sym);
        }, delayMs);
        this.loopUiTimers.add(uiTimer);

        this.loopStepIdx += 1;
        this.loopNextTime += secPerChord;
      }
    };

    this.loopTimer = setInterval(tick, this.LOOKAHEAD_MS);
    tick();
  }

  stopChordLoop(): void {
    if (this.loopTimer) {
      clearInterval(this.loopTimer);
      this.loopTimer = null;
    }
    for (const t of this.loopUiTimers) clearTimeout(t);
    this.loopUiTimers.clear();
  }

  stop(): void {
    this.stopMetronome();
    this.stopChordLoop();
    for (const osc of Array.from(this.activeOscs)) {
      try {
        osc.onended = null;
        osc.stop();
        osc.disconnect();
      } catch {
        // ignore
      }
    }
    this.activeOscs.clear();
    if (this.ctx && this.ctx.state === 'running') {
      void this.ctx.suspend().catch(() => {});
    }
  }

  destroy(): void {
    this.destroyed = true;
    this.stop();
    if (this.unregStopper) {
      this.unregStopper();
      this.unregStopper = null;
    }
    if (this.ctx) {
      const c = this.ctx;
      this.ctx = null;
      void c.close().catch(() => {});
    }
  }
}

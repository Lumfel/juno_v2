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

export class ChordSynth {
  private ctx: AudioContext | null = null;
  private activeOscs = new Set<OscillatorNode>();
  private destroyed = false;
  private unregStopper: (() => void) | null = null;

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
    const ctx = this.ensureContext();
    if (!ctx) return;
    const midis = parseChordVoicing(symbol);
    const now = ctx.currentTime + 0.005;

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
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime + 0.004;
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

  stop(): void {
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

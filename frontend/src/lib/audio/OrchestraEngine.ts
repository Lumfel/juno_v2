/**
 * Offline Web Audio Pocket Orchestra Engine (plain TypeScript, OUTSIDE Svelte $state reactivity).
 *
 * Strictly enforces rules.md & phase.md (Phase 9):
 * - 100% offline Web Audio API synthesis (zero external samples/CDNs).
 * - Schedules notes on `AudioContext.currentTime` with 100 ms lookahead for zero drift.
 * - Supports all 8 instruments: Piano, Violin, Viola, Cello, Flute, Clarinet, Trumpet, Drums/Timpani.
 * - Per-track Mute, Solo, Volume, Pan, Humanize, Loop, BPM override, and sample-accurate Metronome.
 * - Full audio teardown on `stop()` / `destroy()`.
 */

import { engineScheduler } from '../engineScheduler';

export type OrchestraInstrument =
  | 'piano'
  | 'violin'
  | 'viola'
  | 'cello'
  | 'flute'
  | 'clarinet'
  | 'trumpet'
  | 'drums';

export interface SheetNoteEvent {
  track: string;
  instrument: OrchestraInstrument;
  note: string;
  midi: number;
  start_beat: number;
  duration_beats: number;
  velocity: number;
}

export interface TrackMixerState {
  muted: boolean;
  solo: boolean;
  volume: number; // 0..1.25
  pan: number; // -1..1
}

export interface NoteTriggerPayload {
  instrument: OrchestraInstrument;
  track: string;
  midi: number;
  velocity: number;
  xNorm: number; // 0..1 horizontal pitch position for Twinkle & Pop canvas
}

export interface BeatTickPayload {
  beatInBar: number;
  bar: number;
  isDownbeat: boolean;
  running: boolean;
}

const LOOKAHEAD_S = 0.1; // 100 ms lookahead
const SCHEDULER_INTERVAL_MS = 25;
const MAX_VOICES_PER_TICK = 64;
const STALE_EVENT_THRESHOLD_S = 0.25;

const PITCH_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'] as const;

export function midiToNoteName(midi: number, instrument?: OrchestraInstrument): string {
  if (instrument === 'drums') {
    if (midi === 36) return 'Kick';
    if (midi === 38) return 'Snare';
    if (midi === 42) return 'Hi-Hat';
    if (midi === 45) return 'Timpani';
    if (midi === 49) return 'Crash';
  }
  const m = Math.max(0, Math.min(127, Math.round(midi)));
  return `${PITCH_NAMES[m % 12]}${Math.floor(m / 12) - 1}`;
}

export function midiToFrequency(midi: number): number {
  return 440 * Math.pow(2, (midi - 69) / 12);
}

export function noteNameToMidi(note: string): number {
  const low = note.trim().toLowerCase();
  if (low === 'kick' || low === 'bd') return 36;
  if (low === 'snare' || low === 'sd') return 38;
  if (low === 'hihat' || low === 'hat' || low === 'hh') return 42;
  if (low === 'timpani' || low === 'tom') return 45;
  const m = /^([A-Ga-g])([#b]?)(-?\d)$/.exec(note.trim());
  if (!m) return 60;
  const map: Record<string, number> = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
  const semi = (map[m[1].toUpperCase()] ?? 0) + (m[2] === '#' ? 1 : m[2] === 'b' ? -1 : 0);
  return (parseInt(m[3], 10) + 1) * 12 + semi;
}

export class OrchestraEngine {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private scoreGain: GainNode | null = null;
  private compressor: DynamicsCompressorNode | null = null;
  private noiseBuffer: AudioBuffer | null = null;
  private activeSources = new Set<AudioScheduledSourceNode>();

  private events: SheetNoteEvent[] = [];
  private totalBeats = 4;
  private beatsPerBar = 4;
  private bpm = 96;
  private loop = false;
  private metronome = false;
  private humanize = false;
  private mixer: Record<string, TrackMixerState> = {};

  private running = false;
  private startAudioTime = 0;
  private nextEventIdx = 0;
  private nextMetroBeat = 0;
  private timerId: ReturnType<typeof setInterval> | null = null;
  private pendingUiTimeouts = new Set<ReturnType<typeof setTimeout>>();

  private noteListeners = new Set<(p: NoteTriggerPayload) => void>();
  private beatListeners = new Set<(p: BeatTickPayload) => void>();
  private stateListeners = new Set<(running: boolean) => void>();
  private destroyed = false;
  private unregAudioStop: (() => void) | null = null;
  private readonly onPauseAudioEvt = () => this.stop();
  private readonly onShutdownAudioEvt = () => this.destroy();

  constructor() {
    this.unregAudioStop = engineScheduler.registerAudioStopper(() => this.suspendAndStop());
    if (typeof window !== 'undefined') {
      window.addEventListener('juno:pause-audio', this.onPauseAudioEvt);
      window.addEventListener('juno:shutdown-audio', this.onShutdownAudioEvt);
      window.addEventListener('pagehide', this.onShutdownAudioEvt);
      window.addEventListener('beforeunload', this.onShutdownAudioEvt);
    }
  }

  suspendAndStop(): void {
    this.stop();
    if (this.ctx && this.ctx.state === 'running') {
      void this.ctx.suspend().catch(() => {});
    }
  }

  private ensureContext(): AudioContext | null {
    if (this.destroyed || typeof window === 'undefined') return null;
    if (!this.ctx) {
      const AC =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
      this.compressor = this.ctx.createDynamicsCompressor();
      this.compressor.threshold.value = -10;
      this.compressor.ratio.value = 4;
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.value = 0.78;
      this.compressor.connect(this.masterGain);
      this.masterGain.connect(this.ctx.destination);

      // Create reusable 1s white noise buffer for snare/hi-hat/flute breath
      const len = this.ctx.sampleRate;
      const buf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < len; i += 1) {
        data[i] = Math.random() * 2 - 1;
      }
      this.noiseBuffer = buf;
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  onNoteTrigger(cb: (p: NoteTriggerPayload) => void): () => void {
    this.noteListeners.add(cb);
    return () => this.noteListeners.delete(cb);
  }

  onBeatTick(cb: (p: BeatTickPayload) => void): () => void {
    this.beatListeners.add(cb);
    return () => this.beatListeners.delete(cb);
  }

  onStateChange(cb: (running: boolean) => void): () => void {
    this.stateListeners.add(cb);
    return () => this.stateListeners.delete(cb);
  }

  private ensureScoreGain(ctx: AudioContext): GainNode | null {
    if (!this.compressor) return null;
    if (!this.scoreGain) {
      this.scoreGain = ctx.createGain();
      this.scoreGain.gain.setValueAtTime(1.0, ctx.currentTime);
      this.scoreGain.connect(this.compressor);
    }
    return this.scoreGain;
  }

  private trackSource(src: AudioScheduledSourceNode): void {
    this.activeSources.add(src);
    src.onended = () => {
      this.activeSources.delete(src);
      try {
        src.disconnect();
      } catch {
        // Already disconnected
      }
    };
  }

  setConfig(opts: {
    bpm?: number;
    beatsPerBar?: number;
    loop?: boolean;
    metronome?: boolean;
    humanize?: boolean;
    mixer?: Record<string, TrackMixerState>;
  }): void {
    if (opts.bpm !== undefined) {
      const nextBpm = Math.max(30, Math.min(260, opts.bpm));
      if (this.running && this.ctx && nextBpm !== this.bpm) {
        // Re-anchor timeline around the current beat so live BPM changes never trigger a note burst
        const now = this.ctx.currentTime;
        const oldSecPerBeat = 60 / this.bpm;
        const currentBeat = Math.max(0, (now - this.startAudioTime) / oldSecPerBeat);
        const newSecPerBeat = 60 / nextBpm;
        this.startAudioTime = now - currentBeat * newSecPerBeat;
      }
      this.bpm = nextBpm;
    }
    if (opts.beatsPerBar !== undefined) this.beatsPerBar = opts.beatsPerBar;
    if (opts.loop !== undefined) this.loop = opts.loop;
    if (opts.metronome !== undefined) this.metronome = opts.metronome;
    if (opts.humanize !== undefined) this.humanize = opts.humanize;
    if (opts.mixer !== undefined) this.mixer = { ...opts.mixer };
  }

  isRunning(): boolean {
    return this.running;
  }

  playScore(
    events: SheetNoteEvent[],
    opts: { bpm: number; totalBeats: number; beatsPerBar: number }
  ): void {
    this.stop();
    const ctx = this.ensureContext();
    if (!ctx) return;

    this.events = [...events].sort((a, b) => a.start_beat - b.start_beat);
    this.bpm = Math.max(30, Math.min(260, opts.bpm || 96));
    this.beatsPerBar = opts.beatsPerBar || 4;
    this.totalBeats = Math.max(this.beatsPerBar, opts.totalBeats || this.beatsPerBar);
    this.startAudioTime = ctx.currentTime + 0.05;
    this.nextEventIdx = 0;
    this.nextMetroBeat = 0;
    this.running = true;
    engineScheduler.setPlaybackActive('piano', true);
    this.emitState(true);

    this.schedulerTick();
    this.timerId = setInterval(() => this.schedulerTick(), SCHEDULER_INTERVAL_MS);
  }

  stop(): void {
    this.running = false;
    if (this.timerId) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
    for (const id of this.pendingUiTimeouts) {
      clearTimeout(id);
    }
    this.pendingUiTimeouts.clear();

    // Immediately fade & detach score bus and stop every active oscillator/buffer source
    if (this.scoreGain && this.ctx) {
      const oldBus = this.scoreGain;
      this.scoreGain = null;
      try {
        const now = this.ctx.currentTime;
        oldBus.gain.cancelScheduledValues(now);
        oldBus.gain.setValueAtTime(oldBus.gain.value, now);
        oldBus.gain.linearRampToValueAtTime(0.0001, now + 0.015);
        setTimeout(() => {
          try {
            oldBus.disconnect();
          } catch {
            // ignore
          }
        }, 30);
      } catch {
        try {
          oldBus.disconnect();
        } catch {
          // ignore
        }
      }
    }
    for (const src of Array.from(this.activeSources)) {
      try {
        src.onended = null;
        src.stop();
      } catch {
        // Already stopped
      }
      try {
        src.disconnect();
      } catch {
        // Already disconnected
      }
    }
    this.activeSources.clear();
    engineScheduler.setPlaybackActive('piano', false);

    this.emitState(false);
    this.emitBeat({ beatInBar: 1, bar: 1, isDownbeat: true, running: false });
  }

  playNotePreview(
    instrument: OrchestraInstrument,
    noteOrMidi: string | number,
    durationSec = 0.65,
    velocity = 0.85
  ): void {
    const ctx = this.ensureContext();
    if (!ctx || !this.compressor) return;
    const midi = typeof noteOrMidi === 'number' ? noteOrMidi : noteNameToMidi(noteOrMidi);
    const now = ctx.currentTime + 0.005;
    this.triggerVoice(ctx, instrument, midi, now, durationSec, velocity, 0.9, 0);
    this.emitNote({
      instrument,
      track: instrument,
      midi,
      velocity,
      xNorm: Math.max(0.05, Math.min(0.95, (midi - 36) / 48))
    });
  }

  destroy(): void {
    this.destroyed = true;
    this.stop();
    if (this.unregAudioStop) {
      this.unregAudioStop();
      this.unregAudioStop = null;
    }
    if (typeof window !== 'undefined') {
      window.removeEventListener('juno:pause-audio', this.onPauseAudioEvt);
      window.removeEventListener('juno:shutdown-audio', this.onShutdownAudioEvt);
      window.removeEventListener('pagehide', this.onShutdownAudioEvt);
      window.removeEventListener('beforeunload', this.onShutdownAudioEvt);
    }
    this.noteListeners.clear();
    this.beatListeners.clear();
    this.stateListeners.clear();
    if (this.ctx) {
      void this.ctx.close().catch(() => {});
      this.ctx = null;
      this.scoreGain = null;
      this.masterGain = null;
      this.compressor = null;
      this.noiseBuffer = null;
    }
  }

  private emitState(running: boolean): void {
    for (const cb of this.stateListeners) cb(running);
  }

  private emitNote(payload: NoteTriggerPayload): void {
    for (const cb of this.noteListeners) cb(payload);
  }

  private emitBeat(payload: BeatTickPayload): void {
    for (const cb of this.beatListeners) cb(payload);
  }

  private schedulerTick(): void {
    if (!this.running || !this.ctx) return;
    const ctx = this.ctx;
    const secPerBeat = 60 / this.bpm;
    const horizonTime = ctx.currentTime + LOOKAHEAD_S;

    // 1. Schedule metronome ticks inside the 100ms lookahead window
    const maxWholeBeat = Math.ceil(this.totalBeats);
    while (this.nextMetroBeat < maxWholeBeat) {
      const beatTime = this.startAudioTime + this.nextMetroBeat * secPerBeat;
      if (beatTime > horizonTime) break;
      const bpb = Math.max(1, Math.round(this.beatsPerBar));
      const beatInBar = (this.nextMetroBeat % bpb) + 1;
      const bar = Math.floor(this.nextMetroBeat / bpb) + 1;
      const isDownbeat = beatInBar === 1;
      if (this.metronome) {
        this.scheduleMetronomeClick(ctx, beatTime, isDownbeat);
      }
      const delayMs = Math.max(0, (beatTime - ctx.currentTime) * 1000);
      const tId = setTimeout(() => {
        this.pendingUiTimeouts.delete(tId);
        if (this.running) this.emitBeat({ beatInBar, bar, isDownbeat, running: true });
      }, delayMs);
      this.pendingUiTimeouts.add(tId);
      this.nextMetroBeat += 1;
    }

    // 2. Schedule note events inside the 100ms lookahead window (skip stale events & cap per-tick voices)
    const anySolo = Object.values(this.mixer).some((m) => m.solo);
    let scheduledThisTick = 0;
    while (this.nextEventIdx < this.events.length) {
      const ev = this.events[this.nextEventIdx];
      let evTime = this.startAudioTime + ev.start_beat * secPerBeat;
      if (evTime > horizonTime) break;
      this.nextEventIdx += 1;

      if (evTime < ctx.currentTime - STALE_EVENT_THRESHOLD_S) continue;
      if (scheduledThisTick >= MAX_VOICES_PER_TICK) continue;

      const tmix = this.mixer[ev.track] ?? { muted: false, solo: false, volume: 0.85, pan: 0 };
      if (tmix.muted) continue;
      if (anySolo && !tmix.solo) continue;

      let vel = ev.velocity;
      if (this.humanize) {
        evTime = Math.max(ctx.currentTime + 0.002, evTime + (Math.random() - 0.5) * 0.024);
        vel = Math.max(0.2, Math.min(1.0, vel * (0.92 + Math.random() * 0.16)));
      }
      const durSec = Math.max(0.06, ev.duration_beats * secPerBeat);
      this.triggerVoice(ctx, ev.instrument, ev.midi, Math.max(ctx.currentTime + 0.002, evTime), durSec, vel, tmix.volume, tmix.pan);
      scheduledThisTick += 1;

      const delayMs = Math.max(0, (evTime - ctx.currentTime) * 1000);
      const payload: NoteTriggerPayload = {
        instrument: ev.instrument,
        track: ev.track,
        midi: ev.midi,
        velocity: vel,
        xNorm: Math.max(0.05, Math.min(0.95, (ev.midi - 36) / 48))
      };
      const tId = setTimeout(() => {
        this.pendingUiTimeouts.delete(tId);
        if (this.running) this.emitNote(payload);
      }, delayMs);
      this.pendingUiTimeouts.add(tId);
    }

    // 3. End-of-score / Loop handling
    const endTime = this.startAudioTime + this.totalBeats * secPerBeat;
    if (ctx.currentTime >= endTime + 0.05) {
      if (this.loop) {
        this.startAudioTime = ctx.currentTime + 0.04;
        this.nextEventIdx = 0;
        this.nextMetroBeat = 0;
      } else {
        this.stop();
      }
    }
  }

  private scheduleMetronomeClick(ctx: AudioContext, time: number, accent: boolean): void {
    const bus = this.ensureScoreGain(ctx);
    if (!bus) return;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(accent ? 1280 : 880, time);
    g.gain.setValueAtTime(0.001, time);
    g.gain.linearRampToValueAtTime(accent ? 0.18 : 0.1, time + 0.004);
    g.gain.exponentialRampToValueAtTime(0.0008, time + 0.045);
    osc.connect(g);
    g.connect(bus);
    this.trackSource(osc);
    osc.start(time);
    osc.stop(time + 0.05);
  }

  private triggerVoice(
    ctx: AudioContext,
    inst: OrchestraInstrument,
    midi: number,
    time: number,
    dur: number,
    velocity: number,
    trackVol: number,
    pan: number
  ): void {
    const bus = this.ensureScoreGain(ctx);
    if (!bus) return;
    const panner = ctx.createStereoPanner();
    panner.pan.setValueAtTime(Math.max(-1, Math.min(1, pan)), time);
    panner.connect(bus);

    const amp = Math.max(0.02, Math.min(1.0, velocity * trackVol * 0.36));

    if (inst === 'drums') {
      this.synthDrum(ctx, midi, time, amp, panner);
      return;
    }

    const freq = midiToFrequency(midi);
    const outGain = ctx.createGain();
    const filter = ctx.createBiquadFilter();
    filter.connect(outGain);
    outGain.connect(panner);

    if (inst === 'piano') {
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(Math.min(7200, freq * 8), time);
      filter.frequency.exponentialRampToValueAtTime(Math.max(420, freq * 2.2), time + Math.min(1.4, dur + 0.3));

      const osc1 = ctx.createOscillator();
      const osc2 = ctx.createOscillator();
      osc1.type = 'triangle';
      osc2.type = 'sine';
      osc1.frequency.setValueAtTime(freq, time);
      osc2.frequency.setValueAtTime(freq * 2, time);
      const g2 = ctx.createGain();
      g2.gain.value = 0.24;
      osc1.connect(filter);
      osc2.connect(g2);
      g2.connect(filter);

      outGain.gain.setValueAtTime(0.0001, time);
      outGain.gain.linearRampToValueAtTime(amp, time + 0.008);
      outGain.gain.exponentialRampToValueAtTime(Math.max(0.001, amp * 0.28), time + dur);
      outGain.gain.exponentialRampToValueAtTime(0.0005, time + dur + 0.38);

      this.trackSource(osc1);
      this.trackSource(osc2);
      osc1.start(time);
      osc2.start(time);
      osc1.stop(time + dur + 0.42);
      osc2.stop(time + dur + 0.42);
      return;
    }

    if (inst === 'violin' || inst === 'viola' || inst === 'cello') {
      filter.type = 'lowpass';
      const cutoff = inst === 'cello' ? 1450 : inst === 'viola' ? 2100 : 3200;
      filter.frequency.setValueAtTime(cutoff, time);
      filter.Q.value = 1.6;

      const osc = ctx.createOscillator();
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(freq, time);

      // Gentle expressive vibrato
      const lfo = ctx.createOscillator();
      const lfoGain = ctx.createGain();
      lfo.frequency.value = inst === 'cello' ? 4.6 : 5.5;
      lfoGain.gain.value = freq * 0.0055;
      lfo.connect(lfoGain);
      lfoGain.connect(osc.frequency);

      osc.connect(filter);
      const attack = Math.min(0.11, dur * 0.35);
      outGain.gain.setValueAtTime(0.0001, time);
      outGain.gain.linearRampToValueAtTime(amp * 0.72, time + attack);
      outGain.gain.setValueAtTime(amp * 0.68, time + dur);
      outGain.gain.exponentialRampToValueAtTime(0.0006, time + dur + 0.28);

      this.trackSource(osc);
      this.trackSource(lfo);
      osc.start(time);
      lfo.start(time);
      osc.stop(time + dur + 0.32);
      lfo.stop(time + dur + 0.32);
      return;
    }

    if (inst === 'flute') {
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(3600, time);
      const osc = ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, time);
      const osc2 = ctx.createOscillator();
      osc2.type = 'triangle';
      osc2.frequency.setValueAtTime(freq * 2, time);
      const g2 = ctx.createGain();
      g2.gain.value = 0.14;
      osc.connect(filter);
      osc2.connect(g2);
      g2.connect(filter);

      outGain.gain.setValueAtTime(0.0001, time);
      outGain.gain.linearRampToValueAtTime(amp * 0.78, time + 0.055);
      outGain.gain.setValueAtTime(amp * 0.72, time + dur);
      outGain.gain.exponentialRampToValueAtTime(0.0005, time + dur + 0.18);

      this.trackSource(osc);
      this.trackSource(osc2);
      osc.start(time);
      osc2.start(time);
      osc.stop(time + dur + 0.22);
      osc2.stop(time + dur + 0.22);
      return;
    }

    if (inst === 'clarinet') {
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(1900, time);
      const osc = ctx.createOscillator();
      osc.type = 'square';
      osc.frequency.setValueAtTime(freq, time);
      osc.connect(filter);

      outGain.gain.setValueAtTime(0.0001, time);
      outGain.gain.linearRampToValueAtTime(amp * 0.56, time + 0.03);
      outGain.gain.setValueAtTime(amp * 0.52, time + dur);
      outGain.gain.exponentialRampToValueAtTime(0.0005, time + dur + 0.18);

      this.trackSource(osc);
      osc.start(time);
      osc.stop(time + dur + 0.22);
      return;
    }

    // Trumpet (brassy sawtooth with bright filter swell)
    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(900, time);
    filter.frequency.exponentialRampToValueAtTime(3600, time + 0.07);
    filter.frequency.exponentialRampToValueAtTime(2200, time + dur);
    const osc = ctx.createOscillator();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(freq, time);
    osc.connect(filter);

    outGain.gain.setValueAtTime(0.0001, time);
    outGain.gain.linearRampToValueAtTime(amp * 0.68, time + 0.045);
    outGain.gain.setValueAtTime(amp * 0.62, time + dur);
    outGain.gain.exponentialRampToValueAtTime(0.0005, time + dur + 0.2);

    this.trackSource(osc);
    osc.start(time);
    osc.stop(time + dur + 0.24);
  }

  private synthDrum(
    ctx: AudioContext,
    midi: number,
    time: number,
    amp: number,
    dest: AudioNode
  ): void {
    if (midi === 36) {
      // Kick
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.frequency.setValueAtTime(145, time);
      osc.frequency.exponentialRampToValueAtTime(44, time + 0.14);
      g.gain.setValueAtTime(amp * 1.4, time);
      g.gain.exponentialRampToValueAtTime(0.001, time + 0.26);
      osc.connect(g);
      g.connect(dest);
      this.trackSource(osc);
      osc.start(time);
      osc.stop(time + 0.28);
      return;
    }
    if (midi === 38 && this.noiseBuffer) {
      // Snare
      const src = ctx.createBufferSource();
      src.buffer = this.noiseBuffer;
      const bp = ctx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.value = 1800;
      const g = ctx.createGain();
      g.gain.setValueAtTime(amp * 0.9, time);
      g.gain.exponentialRampToValueAtTime(0.001, time + 0.16);
      src.connect(bp);
      bp.connect(g);
      g.connect(dest);
      this.trackSource(src);
      src.start(time);
      src.stop(time + 0.18);
      return;
    }
    if (midi === 42 && this.noiseBuffer) {
      // Hi-hat
      const src = ctx.createBufferSource();
      src.buffer = this.noiseBuffer;
      const hp = ctx.createBiquadFilter();
      hp.type = 'highpass';
      hp.frequency.value = 7200;
      const g = ctx.createGain();
      g.gain.setValueAtTime(amp * 0.55, time);
      g.gain.exponentialRampToValueAtTime(0.001, time + 0.065);
      src.connect(hp);
      hp.connect(g);
      g.connect(dest);
      this.trackSource(src);
      src.start(time);
      src.stop(time + 0.08);
      return;
    }
    // Resonant Timpani
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(104, time);
    osc.frequency.exponentialRampToValueAtTime(78, time + 0.35);
    g.gain.setValueAtTime(amp * 1.15, time);
    g.gain.exponentialRampToValueAtTime(0.001, time + 0.65);
    osc.connect(g);
    g.connect(dest);
    this.trackSource(osc);
    osc.start(time);
    osc.stop(time + 0.68);
  }
}

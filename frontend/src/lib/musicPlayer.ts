/**
 * Offline Background Music Player (preserved from G:\june\juno\js\music.js).
 *
 * Scans local G:\june\juno_v2\music\ via GET /api/music, plays via HTML5 Audio from /music/<file>,
 * supports Rescan, Shuffle (no repeats until every song plays), Next, Play/Pause, Volume,
 * automatic browser gesture unlock on first click if autoplay is blocked, and clean audio
 * release on `beforeunload`, `pagehide`, or Desktop (`pywebview`) hide/exit hooks.
 */

import { listMusicTracks, type MusicTrack } from './bridge';

declare global {
  interface Window {
    __junoPauseAudio?: () => void;
    __junoShutdownAudio?: () => void;
  }
}

export interface MusicSnapshot {
  tracks: MusicTrack[];
  currentTrack: MusicTrack | null;
  on: boolean;
  playing: boolean;
  shuffle: boolean;
  volume: number;
  waitingForTap: boolean;
  statusNote: string;
}

export class JunoMusicPlayer {
  private audio = new Audio();
  private tracks: MusicTrack[] = [];
  private queue: number[] = [];
  private pos = 0;
  private on = false;
  private shuffle = false;
  private volume = 0.35;
  private waitingForTap = false;
  private shuttingDown = false;
  private failed = 0;
  private listeners = new Set<(snap: MusicSnapshot) => void>();
  private unlockHandler: (e: Event) => void;
  private unloadHandler: () => void;

  constructor() {
    this.audio.volume = this.volume;
    this.audio.addEventListener('ended', () => {
      if (this.shuttingDown || !this.on) return;
      this.next();
    });
    this.audio.addEventListener('play', () => {
      if (this.shuttingDown) {
        this.releaseAudioElement();
        return;
      }
      this.emit();
    });
    this.audio.addEventListener('pause', () => this.emit());
    this.audio.addEventListener('error', () => {
      if (this.shuttingDown || !this.on || !this.audio.getAttribute('src')) {
        return;
      }
      if (this.tracks.length && ++this.failed < this.tracks.length) {
        this.next();
      } else {
        this.emit();
      }
    });

    this.unlockHandler = (e: Event) => {
      if (this.shuttingDown) return;
      const target = e.target as HTMLElement | null;
      if (this.waitingForTap && !target?.closest?.('[data-music-toggle]')) {
        this.startPlay();
      }
    };

    this.unloadHandler = () => {
      this.shutdown();
    };

    window.addEventListener('pointerdown', this.unlockHandler, true);
    window.addEventListener('keydown', this.unlockHandler, true);
    window.addEventListener('beforeunload', this.unloadHandler);
    window.addEventListener('pagehide', this.unloadHandler);

    window.__junoPauseAudio = () => this.pauseForBackground();
    window.__junoShutdownAudio = () => this.shutdown();
  }

  subscribe(cb: (snap: MusicSnapshot) => void): () => void {
    this.listeners.add(cb);
    cb(this.getSnapshot());
    return () => this.listeners.delete(cb);
  }

  private current(): MusicTrack | null {
    if (!this.tracks.length || !this.queue.length) return null;
    return this.tracks[this.queue[this.pos]] ?? null;
  }

  getSnapshot(): MusicSnapshot {
    const cur = this.current();
    const playing = !this.shuttingDown && this.on && cur !== null && !this.audio.paused;
    let statusNote: string;
    if (!cur) {
      statusNote = 'No songs found. Put audio files in G:\\june\\juno_v2\\music\\, then press Rescan.';
    } else if (!this.on) {
      statusNote = 'Music is off.';
    } else if (this.waitingForTap) {
      statusNote = `Ready. Click anywhere to start: ${cur.name}`;
    } else {
      statusNote = `Now playing: ${cur.name}`;
    }

    return {
      tracks: this.tracks,
      currentTrack: cur,
      on: this.on,
      playing,
      shuffle: this.shuffle,
      volume: this.volume,
      waitingForTap: this.waitingForTap,
      statusNote
    };
  }

  private emit(): void {
    const snap = this.getSnapshot();
    this.listeners.forEach((cb) => cb(snap));
  }

  private releaseAudioElement(): void {
    try {
      this.audio.pause();
    } catch {
      // Ignore pause errors during teardown
    }
    try {
      this.audio.removeAttribute('src');
      this.audio.src = '';
      this.audio.load();
    } catch {
      // Ignore media release errors during teardown
    }
  }

  private makeQueue(keepFile: string | null): void {
    let order = this.tracks.map((_, i) => i);
    if (this.shuffle) {
      for (let i = order.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [order[i], order[j]] = [order[j], order[i]];
      }
    }
    const k = keepFile ? this.tracks.findIndex((t) => t.file === keepFile) : -1;
    if (k >= 0) {
      if (this.shuffle) {
        order.splice(order.indexOf(k), 1);
        order.unshift(k);
      } else {
        order = order.slice(k).concat(order.slice(0, k));
      }
    }
    this.queue = order;
    this.pos = 0;
  }

  private loadCurrent(): void {
    if (this.shuttingDown) return;
    const cur = this.current();
    if (!cur) {
      this.releaseAudioElement();
      return;
    }
    this.audio.src = cur.url;
    this.audio.volume = this.volume;
  }

  private startPlay(): void {
    if (this.shuttingDown) return;
    const cur = this.current();
    if (!this.on || !cur || !this.audio.src) return;
    this.audio
      .play()
      .then(() => {
        if (this.shuttingDown || !this.on) {
          this.releaseAudioElement();
          return;
        }
        this.waitingForTap = false;
        this.failed = 0;
        this.emit();
      })
      .catch((err: Error) => {
        if (this.shuttingDown) return;
        if (err.name === 'NotAllowedError') {
          this.waitingForTap = true;
          this.emit();
        }
      });
  }

  async scan(): Promise<number> {
    if (this.shuttingDown) return 0;
    try {
      const res = await listMusicTracks();
      if (this.shuttingDown) return 0;
      const prevFile = this.current()?.file ?? null;
      this.tracks = res.tracks;
      const kept = Boolean(prevFile && this.tracks.some((t) => t.file === prevFile));
      this.makeQueue(kept ? prevFile : null);
      if (!kept) {
        this.loadCurrent();
        this.startPlay();
      }
    } catch {
      // Preserve existing queue on transient failure
    }
    this.emit();
    return this.tracks.length;
  }

  configure(opts: { on?: boolean; shuffle?: boolean; volume?: number }): void {
    if (this.shuttingDown) return;
    if (typeof opts.volume === 'number' && !Number.isNaN(opts.volume)) {
      this.volume = Math.max(0, Math.min(1, opts.volume));
      this.audio.volume = this.volume;
    }
    if (typeof opts.shuffle === 'boolean' && opts.shuffle !== this.shuffle) {
      this.shuffle = opts.shuffle;
      this.makeQueue(this.current()?.file ?? null);
    }
    if (typeof opts.on === 'boolean') {
      this.on = opts.on;
      if (this.on) {
        if (!this.audio.getAttribute('src') && this.tracks.length) this.loadCurrent();
        this.startPlay();
      } else {
        this.audio.pause();
        this.waitingForTap = false;
      }
    }
    this.emit();
  }

  toggle(): boolean {
    if (this.shuttingDown) return false;
    if (this.on && this.waitingForTap) {
      this.startPlay();
      return true;
    }
    this.configure({ on: !this.on });
    return this.on;
  }

  next(): void {
    if (this.shuttingDown || !this.tracks.length) return;
    this.pos += 1;
    if (this.pos >= this.queue.length) {
      const last = this.tracks[this.queue[this.queue.length - 1]]?.file;
      this.makeQueue(null);
      if (this.tracks.length > 1 && this.current()?.file === last) {
        const first = this.queue.shift();
        if (first !== undefined) this.queue.push(first);
      }
    }
    this.loadCurrent();
    this.startPlay();
    this.emit();
  }

  /** Pause audio immediately without discarding track/queue (used when hiding to tray). */
  pauseForBackground(): void {
    this.on = false;
    this.waitingForTap = false;
    try {
      this.audio.pause();
    } catch {
      // Ignore pause errors
    }
    this.emit();
  }

  /** Immediately stop playback and detach the Audio element's media source for app/page exit. */
  shutdown(): void {
    this.shuttingDown = true;
    this.on = false;
    this.waitingForTap = false;
    this.releaseAudioElement();
    this.emit();
  }

  destroy(): void {
    this.shutdown();
    window.removeEventListener('pointerdown', this.unlockHandler, true);
    window.removeEventListener('keydown', this.unlockHandler, true);
    window.removeEventListener('beforeunload', this.unloadHandler);
    window.removeEventListener('pagehide', this.unloadHandler);
    delete window.__junoPauseAudio;
    delete window.__junoShutdownAudio;
    this.listeners.clear();
  }
}

/**
 * Offline Background Music Player (preserved from Juno v1 js/music.js).
 *
 * Scans local `music/` via GET /api/music, plays via HTML5 Audio from /music/<file>,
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

export type MusicRepeatMode = 'off' | 'all' | 'one';

export interface MusicPlaylist {
  id: string;
  name: string;
  tracks: string[];
}

export interface MusicSnapshot {
  tracks: MusicTrack[];
  activeTracks: MusicTrack[];
  currentTrack: MusicTrack | null;
  on: boolean;
  playing: boolean;
  shuffle: boolean;
  repeatMode: MusicRepeatMode;
  volume: number;
  progress: number;
  waitingForTap: boolean;
  statusNote: string;
  upNext: MusicTrack[];
  playlists: MusicPlaylist[];
  activePlaylistId: string | null;
}

const LIBRARY_STORAGE_KEY = 'juno_music_library_v1';

interface PersistedMusicLibrary {
  playlists: MusicPlaylist[];
  activePlaylistId: string | null;
  repeatMode: MusicRepeatMode;
}

function isValidRepeatMode(v: unknown): v is MusicRepeatMode {
  return v === 'off' || v === 'all' || v === 'one';
}

function isValidPlaylist(v: unknown): v is MusicPlaylist {
  if (!v || typeof v !== 'object') return false;
  const r = v as Record<string, unknown>;
  return (
    typeof r.id === 'string' &&
    r.id.length > 0 &&
    typeof r.name === 'string' &&
    r.name.trim().length > 0 &&
    Array.isArray(r.tracks) &&
    r.tracks.every((t) => typeof t === 'string')
  );
}

function loadMusicLibrary(): PersistedMusicLibrary {
  const fallback: PersistedMusicLibrary = {
    playlists: [],
    activePlaylistId: null,
    repeatMode: 'all'
  };
  if (typeof window === 'undefined') return fallback;
  try {
    const raw = window.localStorage.getItem(LIBRARY_STORAGE_KEY);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<PersistedMusicLibrary>;
    const playlists = Array.isArray(parsed.playlists) ? parsed.playlists.filter(isValidPlaylist) : [];
    const activePlaylistId =
      typeof parsed.activePlaylistId === 'string' && playlists.some((p) => p.id === parsed.activePlaylistId)
        ? parsed.activePlaylistId
        : null;
    const repeatMode = isValidRepeatMode(parsed.repeatMode) ? parsed.repeatMode : 'all';
    return { playlists, activePlaylistId, repeatMode };
  } catch {
    return fallback;
  }
}

export class JunoMusicPlayer {
  private audio = new Audio();
  private tracks: MusicTrack[] = [];
  private queue: string[] = []; // active playback order by filename
  private pos = 0;
  private currentFileOverride: string | null = null;
  private upNextFiles: string[] = [];
  private historyFiles: string[] = [];
  private playlists: MusicPlaylist[] = [];
  private activePlaylistId: string | null = null;
  private repeatMode: MusicRepeatMode = 'all';
  private on = false;
  private shuffle = false;
  private volume = 0.35;
  private lastProgressEmitAt = 0;
  private waitingForTap = false;
  private shuttingDown = false;
  private failed = 0;
  private listeners = new Set<(snap: MusicSnapshot) => void>();
  private unlockHandler: (e: Event) => void;
  private unloadHandler: () => void;

  constructor() {
    const saved = loadMusicLibrary();
    this.playlists = saved.playlists;
    this.activePlaylistId = saved.activePlaylistId;
    this.repeatMode = saved.repeatMode;

    this.audio.volume = this.volume;
    this.audio.addEventListener('ended', () => {
      if (this.shuttingDown || !this.on) return;
      this.handleTrackEnded();
    });
    this.audio.addEventListener('play', () => {
      if (this.shuttingDown) {
        this.releaseAudioElement();
        return;
      }
      this.emit();
    });
    this.audio.addEventListener('pause', () => this.emit());
    this.audio.addEventListener('loadedmetadata', () => this.emit());
    this.audio.addEventListener('timeupdate', () => {
      if (this.shuttingDown || !this.on) return;
      const now = performance.now();
      if (now - this.lastProgressEmitAt < 250) return;
      this.lastProgressEmitAt = now;
      this.emit();
    });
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

  private persistLibrary(): void {
    if (typeof window === 'undefined') return;
    try {
      const payload: PersistedMusicLibrary = {
        playlists: this.playlists,
        activePlaylistId: this.activePlaylistId,
        repeatMode: this.repeatMode
      };
      window.localStorage.setItem(LIBRARY_STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // Ignore storage quota errors
    }
  }

  subscribe(cb: (snap: MusicSnapshot) => void): () => void {
    this.listeners.add(cb);
    cb(this.getSnapshot());
    return () => this.listeners.delete(cb);
  }

  private trackByFile(file: string | null | undefined): MusicTrack | null {
    if (!file) return null;
    return this.tracks.find((t) => t.file === file) ?? null;
  }

  private getActiveTracks(): MusicTrack[] {
    if (!this.activePlaylistId) return this.tracks;
    const pl = this.playlists.find((p) => p.id === this.activePlaylistId);
    if (!pl) return this.tracks;
    const byFile = new Map(this.tracks.map((t) => [t.file, t]));
    const out: MusicTrack[] = [];
    for (const fn of pl.tracks) {
      const found = byFile.get(fn);
      if (found) out.push(found);
    }
    return out;
  }

  private current(): MusicTrack | null {
    if (this.currentFileOverride) {
      const ov = this.trackByFile(this.currentFileOverride);
      if (ov) return ov;
      this.currentFileOverride = null;
    }
    if (!this.tracks.length || !this.queue.length) return null;
    return this.trackByFile(this.queue[this.pos]);
  }

  getSnapshot(): MusicSnapshot {
    const cur = this.current();
    const activeTracks = this.getActiveTracks();
    const playing = !this.shuttingDown && this.on && cur !== null && !this.audio.paused;
    let statusNote: string;
    if (!this.tracks.length) {
      statusNote = 'No songs found. Put audio files in music/, then press Rescan.';
    } else if (!cur) {
      statusNote = this.activePlaylistId
        ? 'Active playlist is empty. Add songs or switch to All Songs.'
        : 'No track selected.';
    } else if (!this.on) {
      statusNote = 'Music is off.';
    } else if (this.waitingForTap) {
      statusNote = `Ready. Click anywhere to start: ${cur.name}`;
    } else {
      statusNote = `Now playing: ${cur.name}`;
    }

    const byFile = new Map(this.tracks.map((t) => [t.file, t]));
    const upNext: MusicTrack[] = [];
    for (const fn of this.upNextFiles) {
      const tr = byFile.get(fn);
      if (tr) upNext.push(tr);
    }

    const dur = Number.isFinite(this.audio.duration) && this.audio.duration > 0 ? this.audio.duration : 0;
    const progress = dur > 0 ? Math.max(0, Math.min(1, this.audio.currentTime / dur)) : 0;

    return {
      tracks: this.tracks,
      activeTracks,
      currentTrack: cur,
      on: this.on,
      playing,
      shuffle: this.shuffle,
      repeatMode: this.repeatMode,
      volume: this.volume,
      progress,
      waitingForTap: this.waitingForTap,
      statusNote,
      upNext,
      playlists: this.playlists.map((p) => ({ ...p, tracks: [...p.tracks] })),
      activePlaylistId: this.activePlaylistId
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
    const pool = this.getActiveTracks();
    let order = pool.map((t) => t.file);
    if (this.shuffle) {
      for (let i = order.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [order[i], order[j]] = [order[j], order[i]];
      }
    }
    const k = keepFile ? order.indexOf(keepFile) : -1;
    if (k >= 0) {
      if (this.shuffle) {
        order.splice(k, 1);
        order.unshift(keepFile!);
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

  private pushHistory(file: string | null | undefined): void {
    if (!file) return;
    if (this.historyFiles[this.historyFiles.length - 1] === file) return;
    this.historyFiles.push(file);
    if (this.historyFiles.length > 50) {
      this.historyFiles.shift();
    }
  }

  private handleTrackEnded(): void {
    if (this.shuttingDown) return;
    if (this.repeatMode === 'one' && this.current()) {
      try {
        this.audio.currentTime = 0;
      } catch {
        // ignore
      }
      this.startPlay();
      this.emit();
      return;
    }
    this.advance(true);
  }

  private advance(fromEnded: boolean): void {
    if (this.shuttingDown || !this.tracks.length) return;
    const prevFile = this.current()?.file ?? null;

    // 1. Pop from explicit Up Next queue first
    while (this.upNextFiles.length > 0) {
      const nextQueued = this.upNextFiles.shift()!;
      if (this.trackByFile(nextQueued)) {
        this.pushHistory(prevFile);
        const idx = this.queue.indexOf(nextQueued);
        if (idx >= 0) {
          this.currentFileOverride = null;
          this.pos = idx;
        } else {
          this.currentFileOverride = nextQueued;
        }
        this.loadCurrent();
        this.startPlay();
        this.emit();
        return;
      }
    }

    // 2. Normal / shuffled order in active queue
    this.currentFileOverride = null;
    if (!this.queue.length) {
      this.makeQueue(null);
      if (!this.queue.length) {
        this.on = false;
        this.releaseAudioElement();
        this.emit();
        return;
      }
    }

    this.pushHistory(prevFile);
    this.pos += 1;
    if (this.pos >= this.queue.length) {
      if (fromEnded && this.repeatMode === 'off') {
        this.pos = Math.max(0, this.queue.length - 1);
        this.on = false;
        this.waitingForTap = false;
        try {
          this.audio.pause();
        } catch {
          // ignore
        }
        this.emit();
        return;
      }
      const last = this.queue[this.queue.length - 1];
      this.makeQueue(null);
      if (this.queue.length > 1 && this.queue[0] === last) {
        const first = this.queue.shift();
        if (first !== undefined) this.queue.push(first);
      }
    }
    this.loadCurrent();
    this.startPlay();
    this.emit();
  }

  async scan(): Promise<number> {
    if (this.shuttingDown) return 0;
    try {
      const res = await listMusicTracks();
      if (this.shuttingDown) return 0;
      const prevFile = this.current()?.file ?? null;
      this.tracks = res.tracks;
      const validSet = new Set(this.tracks.map((t) => t.file));
      this.upNextFiles = this.upNextFiles.filter((f) => validSet.has(f));
      const kept = Boolean(prevFile && validSet.has(prevFile));
      if (!kept) this.currentFileOverride = null;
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

  configure(opts: { on?: boolean; shuffle?: boolean; volume?: number; repeatMode?: MusicRepeatMode }): void {
    if (this.shuttingDown) return;
    if (typeof opts.volume === 'number' && !Number.isNaN(opts.volume)) {
      this.volume = Math.max(0, Math.min(1, opts.volume));
      this.audio.volume = this.volume;
    }
    if (opts.repeatMode && isValidRepeatMode(opts.repeatMode)) {
      this.repeatMode = opts.repeatMode;
      this.persistLibrary();
    }
    if (typeof opts.shuffle === 'boolean' && opts.shuffle !== this.shuffle) {
      this.shuffle = opts.shuffle;
      this.makeQueue(this.current()?.file ?? null);
    }
    if (typeof opts.on === 'boolean') {
      this.on = opts.on;
      if (this.on) {
        if (!this.audio.getAttribute('src') && (this.queue.length || this.currentFileOverride)) {
          this.loadCurrent();
        }
        this.startPlay();
      } else {
        this.audio.pause();
        this.waitingForTap = false;
      }
    }
    this.emit();
  }

  setRepeatMode(mode: MusicRepeatMode): void {
    if (this.shuttingDown || !isValidRepeatMode(mode)) return;
    this.repeatMode = mode;
    this.persistLibrary();
    this.emit();
  }

  cycleRepeatMode(): MusicRepeatMode {
    const next: MusicRepeatMode =
      this.repeatMode === 'off' ? 'all' : this.repeatMode === 'all' ? 'one' : 'off';
    this.setRepeatMode(next);
    return next;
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

  playTrack(filename: string): void {
    if (this.shuttingDown) return;
    const found = this.trackByFile(filename);
    if (!found) return;
    const prevFile = this.current()?.file ?? null;
    if (prevFile && prevFile !== filename) {
      this.pushHistory(prevFile);
    }
    const idx = this.queue.indexOf(filename);
    if (idx >= 0) {
      this.currentFileOverride = null;
      this.pos = idx;
    } else {
      this.currentFileOverride = filename;
    }
    this.on = true;
    this.loadCurrent();
    this.startPlay();
    this.emit();
  }

  next(): void {
    this.advance(false);
  }

  prev(): void {
    if (this.shuttingDown || !this.tracks.length) return;
    if (this.audio.currentTime > 3) {
      try {
        this.audio.currentTime = 0;
      } catch {
        // ignore
      }
      if (this.on) this.startPlay();
      this.emit();
      return;
    }
    while (this.historyFiles.length > 0) {
      const prevFile = this.historyFiles.pop()!;
      if (this.trackByFile(prevFile)) {
        const idx = this.queue.indexOf(prevFile);
        if (idx >= 0) {
          this.currentFileOverride = null;
          this.pos = idx;
        } else {
          this.currentFileOverride = prevFile;
        }
        this.loadCurrent();
        if (this.on) this.startPlay();
        this.emit();
        return;
      }
    }
    if (this.queue.length > 0) {
      this.currentFileOverride = null;
      this.pos = (this.pos - 1 + this.queue.length) % this.queue.length;
      this.loadCurrent();
      if (this.on) this.startPlay();
      this.emit();
    }
  }

  enqueueTrack(filename: string): void {
    if (this.shuttingDown || !this.trackByFile(filename)) return;
    this.upNextFiles.push(filename);
    this.emit();
  }

  removeFromQueue(index: number): void {
    if (this.shuttingDown || index < 0 || index >= this.upNextFiles.length) return;
    this.upNextFiles.splice(index, 1);
    this.emit();
  }

  moveQueueItem(index: number, dir: -1 | 1): void {
    if (this.shuttingDown) return;
    const target = index + dir;
    if (index < 0 || index >= this.upNextFiles.length || target < 0 || target >= this.upNextFiles.length) {
      return;
    }
    const tmp = this.upNextFiles[index];
    this.upNextFiles[index] = this.upNextFiles[target];
    this.upNextFiles[target] = tmp;
    this.emit();
  }

  clearQueue(): void {
    if (this.shuttingDown) return;
    this.upNextFiles = [];
    this.emit();
  }

  createPlaylist(name: string): MusicPlaylist | null {
    const clean = name.trim().slice(0, 60);
    if (!clean) return null;
    const pl: MusicPlaylist = {
      id: `pl_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 5)}`,
      name: clean,
      tracks: []
    };
    this.playlists = [...this.playlists, pl];
    this.persistLibrary();
    this.emit();
    return pl;
  }

  deletePlaylist(id: string): void {
    const before = this.playlists.length;
    this.playlists = this.playlists.filter((p) => p.id !== id);
    if (this.playlists.length === before) return;
    if (this.activePlaylistId === id) {
      this.activePlaylistId = null;
      this.makeQueue(this.current()?.file ?? null);
    }
    this.persistLibrary();
    this.emit();
  }

  addTrackToPlaylist(playlistId: string, filename: string): void {
    if (!this.trackByFile(filename)) return;
    let changed = false;
    this.playlists = this.playlists.map((p) => {
      if (p.id !== playlistId) return p;
      if (p.tracks.includes(filename)) return p;
      changed = true;
      return { ...p, tracks: [...p.tracks, filename] };
    });
    if (!changed) return;
    if (this.activePlaylistId === playlistId) {
      this.makeQueue(this.current()?.file ?? null);
    }
    this.persistLibrary();
    this.emit();
  }

  removeTrackFromPlaylist(playlistId: string, filename: string): void {
    let changed = false;
    this.playlists = this.playlists.map((p) => {
      if (p.id !== playlistId) return p;
      const next = p.tracks.filter((f) => f !== filename);
      if (next.length === p.tracks.length) return p;
      changed = true;
      return { ...p, tracks: next };
    });
    if (!changed) return;
    if (this.activePlaylistId === playlistId) {
      this.makeQueue(this.current()?.file ?? null);
    }
    this.persistLibrary();
    this.emit();
  }

  selectPlaylist(playlistId: string | null): void {
    if (playlistId !== null && !this.playlists.some((p) => p.id === playlistId)) {
      return;
    }
    this.activePlaylistId = playlistId;
    this.currentFileOverride = null;
    this.makeQueue(this.current()?.file ?? null);
    if (this.on && this.queue.length > 0 && !this.queue.includes(this.current()?.file ?? '')) {
      this.loadCurrent();
      this.startPlay();
    }
    this.persistLibrary();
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

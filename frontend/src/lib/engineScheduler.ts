/**
 * Centralized Active-Tab Focus & Resource Scheduler (plain TypeScript, OUTSIDE Svelte $state reactivity).
 *
 * Enforces single-active-tab CPU/GPU/audio/mic discipline:
 * - Only the currently active tab holds RAF loops, WebGL contexts, Web Audio contexts, or mic streams.
 * - Minimizing or hiding the window (`document.visibilitychange`) pauses all active RAF engines immediately
 *   and resumes ONLY the active tab's eligible engines when focus returns.
 * - Tracks live MediaStreams, Audio stoppers, unsaved edit dirty flags, and active playback flags so
 *   tab switches and the "Exit & Release Drive" shutdown sequence tear down cleanly with zero leaked handles.
 */

import type { PageId } from './particleEngine';

export interface ManagedEngine {
  id: string;
  /** Pages on which this engine is allowed to run. Omit or pass '*' to run on all pages except excluded. */
  activePages?: PageId[] | '*';
  /** Optional pages on which this engine must always be paused (e.g. 'gallery' for 2D/3D backdrop). */
  excludePages?: PageId[];
  pause: () => void;
  resume: () => void;
  /** Optional hard teardown called on app exit or explicit tab release. */
  dispose?: () => void;
}

class JunoEngineScheduler {
  private activePage: PageId = 'landing';
  private windowHidden = typeof document !== 'undefined' ? document.hidden : false;
  private windowBlurred =
    typeof document !== 'undefined' && typeof document.hasFocus === 'function' ? !document.hasFocus() : false;
  private engines = new Map<string, ManagedEngine>();
  private mediaStreams = new Set<MediaStream>();
  private audioStoppers = new Set<() => void>();
  private dirtySources = new Set<string>();
  private playbackSources = new Set<string>();
  private initialized = false;

  private readonly onVisibilityChange = () => {
    this.windowHidden = typeof document !== 'undefined' ? document.hidden : false;
    this.reconcile();
  };

  private readonly onWindowBlur = () => {
    this.windowBlurred = true;
    this.reconcile();
  };

  private readonly onWindowFocus = () => {
    this.windowBlurred = false;
    this.windowHidden = typeof document !== 'undefined' ? document.hidden : false;
    this.reconcile();
  };

  init(): () => void {
    if (this.initialized || typeof document === 'undefined') {
      return () => {};
    }
    this.initialized = true;
    this.windowHidden = document.hidden;
    this.windowBlurred = typeof document.hasFocus === 'function' ? !document.hasFocus() : false;
    document.addEventListener('visibilitychange', this.onVisibilityChange);
    window.addEventListener('blur', this.onWindowBlur);
    window.addEventListener('focus', this.onWindowFocus);
    return () => {
      document.removeEventListener('visibilitychange', this.onVisibilityChange);
      window.removeEventListener('blur', this.onWindowBlur);
      window.removeEventListener('focus', this.onWindowFocus);
      this.initialized = false;
    };
  }

  private isEligible(engine: ManagedEngine): boolean {
    if (this.windowHidden || this.windowBlurred) return false;
    if (engine.excludePages && engine.excludePages.includes(this.activePage)) return false;
    if (!engine.activePages || engine.activePages === '*') return true;
    return engine.activePages.includes(this.activePage);
  }

  private reconcile(): void {
    for (const eng of this.engines.values()) {
      try {
        if (this.isEligible(eng)) {
          eng.resume();
        } else {
          eng.pause();
        }
      } catch {
        // Keep scheduler resilient if an engine is mid-teardown
      }
    }
  }

  setActivePage(next: PageId): void {
    if (this.activePage !== next) {
      // Release any live mic stream when switching away from the current tab
      this.releaseAllMediaStreams();
    }
    this.activePage = next;
    this.reconcile();
  }

  getActivePage(): PageId {
    return this.activePage;
  }

  registerEngine(engine: ManagedEngine): () => void {
    this.engines.set(engine.id, engine);
    try {
      if (this.isEligible(engine)) {
        engine.resume();
      } else {
        engine.pause();
      }
    } catch {
      // Ignore transient startup error
    }
    return () => {
      const existing = this.engines.get(engine.id);
      if (existing === engine) {
        this.engines.delete(engine.id);
      }
    };
  }

  registerMediaStream(stream: MediaStream): () => void {
    this.mediaStreams.add(stream);
    return () => {
      this.mediaStreams.delete(stream);
    };
  }

  releaseAllMediaStreams(): void {
    for (const stream of Array.from(this.mediaStreams)) {
      try {
        for (const track of stream.getTracks()) {
          track.stop();
        }
      } catch {
        // Already stopped
      }
      this.mediaStreams.delete(stream);
    }
  }

  registerAudioStopper(stopper: () => void): () => void {
    this.audioStoppers.add(stopper);
    return () => {
      this.audioStoppers.delete(stopper);
    };
  }

  stopAllAudio(): void {
    for (const stop of Array.from(this.audioStoppers)) {
      try {
        stop();
      } catch {
        // Ignore teardown errors
      }
    }
    this.playbackSources.clear();
  }

  setUnsaved(source: string, dirty: boolean): void {
    if (dirty) this.dirtySources.add(source);
    else this.dirtySources.delete(source);
  }

  hasUnsavedChanges(): boolean {
    return this.dirtySources.size > 0;
  }

  getUnsavedSources(): string[] {
    return Array.from(this.dirtySources);
  }

  setPlaybackActive(source: string, active: boolean): void {
    if (active) this.playbackSources.add(source);
    else this.playbackSources.delete(source);
  }

  hasActivePlayback(): boolean {
    return this.playbackSources.size > 0;
  }

  getActivePlaybackSources(): string[] {
    return Array.from(this.playbackSources);
  }

  /** Hard teardown called right before Desktop/Web Exit & Release Drive. */
  shutdownAll(): void {
    this.stopAllAudio();
    this.releaseAllMediaStreams();
    for (const eng of Array.from(this.engines.values())) {
      try {
        eng.pause();
        eng.dispose?.();
      } catch {
        // Continue tearing down remaining engines
      }
    }
    this.engines.clear();
  }
}

export const engineScheduler = new JunoEngineScheduler();

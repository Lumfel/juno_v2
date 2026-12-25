<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import AboutView from './components/AboutView.svelte';
  import HomeView from './components/HomeView.svelte';
  import JunoLogo from './components/JunoLogo.svelte';
  import MorphView from './components/MorphView.svelte';
  import {
    createAmbientEngine,
    createJellyPhysics,
    type AmbientController
  } from './lib/ambientEngine';
  import {
    loadCommandPanelSettings,
    saveCommandPanelSettings,
    type CommandPanelSettings,
    type CommandPanelStyle,
    type CommandPanelTransition
  } from './lib/commandPanelSettings';
  import { engineScheduler } from './lib/engineScheduler';
  import { JunoMusicPlayer, type MusicSnapshot } from './lib/musicPlayer';
  import {
    confirmExitDesktop,
    configureCrossAppDictation,
    fetchSystemSessionToken,
    getHealth,
    getOllamaModels,
    getReminderNotifications,
    getSettings,
    getVoiceStatus,
    getWindowState,
    hideToTray,
    isDesktopRuntime,
    minimizeWindow,
    requestSystemShutdown,
    setCloseToTray,
    toggleMaximizeWindow,
    undoActionById,
    unloadVoiceModels,
    updateSetting,
    type ChatMode,
    type HealthInfo,
    type VoiceDevicePreference,
    type VoiceStatus
  } from './lib/bridge';
  import {
    createParticleStage,
    type Bg3dMode,
    type ForceMode,
    type MorphShape,
    type PageId,
    type ParticleStageController
  } from './lib/particleEngine';
  import {
    THEMES,
    THEME_ORDER,
    applyThemeToDom,
    isValidThemeKey,
    type AmbientBgMode,
    type ThemeKey
  } from './lib/themes';

  let page = $state<PageId>('landing');
  let themeKey = $state<ThemeKey>('paul');
  let assistantName = $state('Juno');
  let activeModel = $state('qwen3:4b');
  let voiceDevicePref = $state<VoiceDevicePreference>('auto');
  let voiceUnloading = $state(false);
  let ollamaOnline = $state(false);
  let ollamaModels = $state<string[]>([]);
  let health = $state<HealthInfo | null>(null);
  let voiceStatus = $state<VoiceStatus | null>(null);
  let desktopMode = $state(false);
  let trayActive = $state(false);
  let closeToTray = $state(false);
  const seenReminderIds = new Set<number>();
  let reminderPollTimer: ReturnType<typeof setInterval> | null = null;

  // Effects, Performance, Poem & Music preferences
  let grainPref = $state<'auto' | 'off' | 'soft' | 'strong'>('auto');
  let bgModePref = $state<'follow' | AmbientBgMode>('follow');
  let particles3dEnabled = $state(true);
  let musescoreExePath = $state('');
  let jellyOn = $state(true);
  let poemLoop = $state(true);

  // Clean Exit Confirmation Modal & Web Safe-Eject state
  let exitModalOpen = $state(false);
  let exitBusy = $state(false);
  let exitHasUnsaved = $state(false);
  let exitHasPlayback = $state(false);
  let webShutdownDone = $state(false);

  // Juno Orb Voice Modal + Hybrid Offline TTS + Opt-In Desktop Cross-App Dictation
  let voiceOrbOpen = $state(false);
  let voiceOrbOpenSeq = $state(0);
  let voiceOrbMode = $state<'dictate' | 'tts'>('dictate');
  let voiceOrbCrossApp = $state(false);
  let voiceOrbAutoStart = $state(false);
  let voiceOrbAutoStartTts = $state(false);
  let voiceOrbInitialText = $state('');
  let ttsRate = $state(1.0);
  let crossAppDictationEnabled = $state(false);
  let crossAppDictationHotkey = $state('ctrl+alt+space');
  let lastEditableTarget: HTMLElement | null = null;
  let lastEditableRange: Range | null = null;
  let unregParticles: (() => void) | null = null;
  let unregAmbient: (() => void) | null = null;
  let unregMusicStop: (() => void) | null = null;
  let destroyScheduler: (() => void) | null = null;
  let visualMountGen = 0;
  let musicSnap = $state<MusicSnapshot>({
    tracks: [],
    activeTracks: [],
    currentTrack: null,
    on: false,
    playing: false,
    shuffle: false,
    repeatMode: 'all',
    volume: 0.35,
    progress: 0,
    waitingForTap: false,
    statusNote: 'Scanning music folder...',
    upNext: [],
    playlists: [],
    activePlaylistId: null
  });
  let musicPlayer = $state.raw<JunoMusicPlayer | null>(null);
  let unsubMusic: (() => void) | null = null;

  // Drawers & Toasts
  let themeDrawerOpen = $state(false);
  let settingsDrawerOpen = $state(false);
  let toast = $state<{ msg: string; undoId?: number } | null>(null);
  let toastTimer: ReturnType<typeof setTimeout> | null = null;

  // Cross-view handoff & refresh
  let handoffPrompt = $state<{ text: string; mode: ChatMode; id: number } | null>(null);
  let workspaceRefresh = $state(0);
  let galleryZen = $state(false);

  // Background 3D controls (persisted in SQLite settings, managed inside General Settings)
  let bg3dMode = $state<Bg3dMode>('juno_3d');
  let morphShape = $state<MorphShape>('emblem');
  let bg3dScale = $state(1.0);
  let bg3dSpread = $state(1.0);
  let bg3dOpacity = $state(0.65);
  let forceMode = $state<ForceMode>('repel');
  let forceRadius = $state(115);
  let autoMorph = $state(false);
  let commandPanelSettings = $state<CommandPanelSettings>(loadCommandPanelSettings());
  const settingSaveTimers = new Map<string, ReturnType<typeof setTimeout>>();

  function updateCommandPanelSettings(patch: Partial<CommandPanelSettings>) {
    const wasEnabled = commandPanelSettings.enabled;
    commandPanelSettings = { ...commandPanelSettings, ...patch };
    saveCommandPanelSettings(commandPanelSettings);
    if (wasEnabled && patch.enabled === false && page === 'landing') {
      settingsDrawerOpen = true;
    }
  }

  function cycleNextTheme() {
    const idx = THEME_ORDER.indexOf(themeKey);
    const next = THEME_ORDER[(idx + 1) % THEME_ORDER.length];
    selectTheme(next, true);
  }

  function persistSettingDebounced(key: string, value: unknown, delayMs = 240) {
    const prev = settingSaveTimers.get(key);
    if (prev) clearTimeout(prev);
    settingSaveTimers.set(
      key,
      setTimeout(() => {
        settingSaveTimers.delete(key);
        void updateSetting(key, value).catch(() => {});
      }, delayMs)
    );
  }

  // Canvas DOM refs
  let particleCanvas = $state<HTMLCanvasElement | null>(null);
  let ambientCanvas = $state<HTMLCanvasElement | null>(null);
  let particleCtrl: ParticleStageController | null = null;
  let ambientCtrl: AmbientController | null = null;
  let destroyJelly: (() => void) | null = null;

  const PAGE_LABELS: Record<PageId, string> = {
    landing: 'Home · Local Space',
    chat: 'Chat · Offline Companion',
    workspace: 'Workspace · Gantt, Workflow & Ledger',
    ledger: 'Ledger · Double-Entry Accounting',
    word: 'Word · Offline Document & Grammar Studio',
    slides: 'Slides · Offline Deck & Presentation Studio',
    study: 'Study · Offline SM-2 Flashcards & Pomodoro',
    piano: 'Piano · Offline Pocket Orchestra & Sheet Studio',
    translator: 'Translator · 6-Language Offline RBMT & Grammar',
    gallery: 'Juno Gallery',
    about: 'About · Y2K Aerogel Archive'
  };

  const activeTheme = $derived(THEMES[themeKey] ?? THEMES.paul);
  const effectiveBgMode = $derived<AmbientBgMode>(
    bgModePref === 'follow' ? (activeTheme.bgMode ?? 'off') : bgModePref
  );
  const grainOpacity = $derived.by(() => {
    if (grainPref === 'off') return 0;
    if (grainPref === 'soft') return 0.14;
    if (grainPref === 'strong') return 0.32;
    return activeTheme.grain || 0;
  });

  function showToast(msg: string, undoId?: number) {
    toast = { msg, undoId };
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toast = null;
    }, undoId ? 7500 : 3800);
  }

  async function handleUndoToast() {
    if (!toast?.undoId) return;
    const id = toast.undoId;
    try {
      await undoActionById(id);
      toast = null;
      workspaceRefresh += 1;
      await syncSettingsFromBackend();
      showToast('Reverted previous action.');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Undo failed.');
    }
  }

  function navigate(next: PageId) {
    if (next !== 'gallery') galleryZen = false;
    page = next;
    themeDrawerOpen = false;
    settingsDrawerOpen = false;
    particleCtrl?.setPage(next);
    ambientCtrl?.setPage(next);
    engineScheduler.setActivePage(next);
  }

  function teardownVisualEngines() {
    visualMountGen += 1;
    unregParticles?.();
    unregParticles = null;
    unregAmbient?.();
    unregAmbient = null;
    particleCtrl?.destroy();
    particleCtrl = null;
    ambientCtrl?.destroy();
    ambientCtrl = null;
    if (typeof document !== 'undefined') {
      document.body.setAttribute('data-bg-mode', 'off');
    }
  }

  async function mountVisualEngines() {
    teardownVisualEngines();
    if (!particles3dEnabled) return;
    const gen = ++visualMountGen;
    await tick();
    // Stale async mount guard (V2-H-03): bail out cleanly if superseded or disabled during tick()
    if (gen !== visualMountGen || !particles3dEnabled) return;
    if (particleCanvas) {
      particleCtrl = createParticleStage(particleCanvas, themeKey, {
        mode: bg3dMode,
        shape: morphShape,
        scale: bg3dScale,
        spread: bg3dSpread,
        opacity: bg3dOpacity,
        forceMode,
        forceRadius,
        autoMorph
      });
      particleCtrl.setPage(page);
      particleCtrl.onShapeChange((s) => (morphShape = s));
      unregParticles = engineScheduler.registerEngine({
        id: 'particles-3d',
        activePages: '*',
        excludePages: ['word', 'slides', 'ledger', 'workspace', 'study', 'gallery'],
        pause: () => particleCtrl?.setPaused(true),
        resume: () => particleCtrl?.setPaused(false),
        dispose: () => {
          particleCtrl?.destroy();
          particleCtrl = null;
        }
      });
    }
    if (ambientCanvas) {
      ambientCtrl = createAmbientEngine(ambientCanvas, themeKey);
      ambientCtrl.setPage(page);
      ambientCtrl.update(themeKey, bgModePref);
      unregAmbient = engineScheduler.registerEngine({
        id: 'ambient-bg',
        activePages: '*',
        excludePages: ['word', 'slides', 'ledger', 'workspace', 'study', 'gallery'],
        pause: () => ambientCtrl?.setPaused(true),
        resume: () => ambientCtrl?.setPaused(false),
        dispose: () => {
          ambientCtrl?.destroy();
          ambientCtrl = null;
        }
      });
    }
  }

  function changeBg3dMode(next: Bg3dMode, persist = true) {
    bg3dMode = next;
    const enabled = next !== 'none';
    const wasEnabled = particles3dEnabled;
    particles3dEnabled = enabled;
    if (!enabled) {
      teardownVisualEngines();
    } else if (!wasEnabled || !particleCtrl) {
      void mountVisualEngines();
    } else {
      particleCtrl.setVisualOptions({ mode: next, shape: morphShape });
    }
    if (persist) {
      void updateSetting('bg_3d_mode', next).catch(() => {});
      void updateSetting('particles_3d_enabled', enabled).catch(() => {});
    }
  }

  function changeBg3dShape(next: MorphShape, persist = true) {
    morphShape = next;
    particleCtrl?.setVisualOptions({ mode: bg3dMode, shape: next });
    if (persist) {
      void updateSetting('bg_3d_shape', next).catch(() => {});
    }
  }

  function changeBg3dScale(next: number, persist = true) {
    bg3dScale = Math.max(0.5, Math.min(2.0, Number(next.toFixed(2))));
    particleCtrl?.setVisualOptions({ scale: bg3dScale });
    if (persist) persistSettingDebounced('bg_3d_scale', bg3dScale);
  }

  function changeBg3dSpread(next: number, persist = true) {
    bg3dSpread = Math.max(0.5, Math.min(2.5, Number(next.toFixed(2))));
    particleCtrl?.setVisualOptions({ spread: bg3dSpread });
    if (persist) persistSettingDebounced('bg_3d_spread', bg3dSpread);
  }

  function changeBg3dOpacity(next: number, persist = true) {
    bg3dOpacity = Math.max(0.15, Math.min(1.0, Number(next.toFixed(2))));
    particleCtrl?.setVisualOptions({ opacity: bg3dOpacity });
    if (persist) persistSettingDebounced('bg_3d_opacity', bg3dOpacity);
  }

  function changeBg3dForceMode(next: ForceMode, persist = true) {
    forceMode = next;
    particleCtrl?.setForceMode(next);
    if (persist) void updateSetting('bg_3d_force_mode', next).catch(() => {});
  }

  function changeBg3dForceRadius(next: number, persist = true) {
    forceRadius = Math.max(45, Math.min(190, Math.round(next)));
    particleCtrl?.setForceRadius(forceRadius);
    if (persist) persistSettingDebounced('bg_3d_force_radius', forceRadius);
  }

  function toggleBg3dAutoMorph(persist = true) {
    autoMorph = !autoMorph;
    particleCtrl?.setAutoMorph(autoMorph);
    if (persist) void updateSetting('bg_3d_auto_morph', autoMorph).catch(() => {});
  }

  function resetBg3dDefaults() {
    changeBg3dMode('juno_3d', true);
    changeBg3dShape('emblem', true);
    changeBg3dScale(1.0, true);
    changeBg3dSpread(1.0, true);
    changeBg3dOpacity(0.65, true);
    changeBg3dForceMode('repel', true);
    changeBg3dForceRadius(115, true);
    autoMorph = false;
    particleCtrl?.setAutoMorph(false);
    void updateSetting('bg_3d_auto_morph', false).catch(() => {});
    showToast('Background 3D controls reset to defaults.');
  }

  function openExitModal() {
    if (webShutdownDone) return;
    themeDrawerOpen = false;
    settingsDrawerOpen = false;
    exitHasUnsaved = engineScheduler.hasUnsavedChanges();
    exitHasPlayback = engineScheduler.hasActivePlayback() || musicSnap.playing;
    exitModalOpen = true;
  }

  async function handleConfirmExit() {
    if (exitBusy) return;
    exitBusy = true;
    try {
      engineScheduler.shutdownAll();
      musicPlayer?.destroy();
      let serverShutdownOk = false;
      try {
        await requestSystemShutdown();
        serverShutdownOk = true;
      } catch {
        serverShutdownOk = false;
      }
      if (desktopMode) {
        // Single-path desktop teardown (V2-M-01): only invoke pywebview fallback if server shutdown failed
        if (!serverShutdownOk) {
          await confirmExitDesktop();
        }
      } else {
        exitModalOpen = false;
        webShutdownDone = true;
      }
    } finally {
      exitBusy = false;
    }
  }

  async function handleMinimizeToTrayFromModal() {
    exitModalOpen = false;
    await hideToTray();
  }

  function selectTheme(key: ThemeKey, persist = true) {
    themeKey = key;
    applyThemeToDom(key);
    particleCtrl?.setTheme(key);
    ambientCtrl?.update(key, bgModePref);
    if (persist) {
      void updateSetting('theme', key).catch(() => {});
    }
  }

  function changeBgMode(next: 'follow' | AmbientBgMode) {
    bgModePref = next;
    ambientCtrl?.update(themeKey, next);
    void updateSetting('ambient', next !== 'off').catch(() => {});
  }

  function changeGrain(next: 'auto' | 'off' | 'soft' | 'strong') {
    grainPref = next;
    void updateSetting('grain', next !== 'off').catch(() => {});
  }

  function changeJelly(enabled: boolean) {
    jellyOn = enabled;
    void updateSetting('jelly', enabled).catch(() => {});
  }

  function changePoemLoop(enabled: boolean) {
    poemLoop = enabled;
    void updateSetting('poem_loop', enabled).catch(() => {});
  }

  function changeCloseToTray(enabled: boolean) {
    closeToTray = enabled;
    void setCloseToTray(enabled).catch(() => {});
    void updateSetting('close_to_tray', enabled).catch(() => {});
  }

  function openVoiceOrb(opts?: {
    mode?: 'dictate' | 'tts';
    crossApp?: boolean;
    autoStart?: boolean;
    autoStartTts?: boolean;
    text?: string;
  }) {
    voiceOrbMode = opts?.mode ?? 'dictate';
    voiceOrbCrossApp = Boolean(opts?.crossApp);
    voiceOrbAutoStart = Boolean(opts?.autoStart);
    voiceOrbAutoStartTts = Boolean(opts?.autoStartTts);
    voiceOrbInitialText = opts?.text ?? '';
    voiceOrbOpenSeq += 1;
    themeDrawerOpen = false;
    settingsDrawerOpen = false;
    voiceOrbOpen = true;
  }

  function changeTtsRate(next: number, persist = true) {
    ttsRate = Math.max(0.6, Math.min(1.6, Number(next.toFixed(2))));
    if (persist) persistSettingDebounced('tts_rate', ttsRate);
  }

  async function changeVoiceDevice(pref: VoiceDevicePreference) {
    voiceDevicePref = pref;
    try {
      await updateSetting('voice_device', pref);
      voiceStatus = await getVoiceStatus();
      const label = pref === 'auto' ? 'Auto (GPU if available)' : pref === 'cuda' ? 'GPU (CUDA)' : 'CPU Only';
      showToast(`Voice compute mode set to ${label}.`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Could not update voice compute mode.');
    }
  }

  async function handleUnloadVoiceModels() {
    if (voiceUnloading) return;
    voiceUnloading = true;
    try {
      const res = await unloadVoiceModels();
      voiceStatus = res.status;
      showToast(
        res.unloaded_stt || res.unloaded_tts
          ? 'Voice models unloaded — VRAM/RAM freed.'
          : 'No warm voice models loaded.'
      );
    } catch {
      showToast('Could not unload voice models.');
    } finally {
      voiceUnloading = false;
    }
  }

  async function changeCrossAppDictation(enabled: boolean, hotkey = crossAppDictationHotkey, persist = true) {
    crossAppDictationEnabled = enabled;
    crossAppDictationHotkey = hotkey;
    if (desktopMode) {
      try {
        const res = await configureCrossAppDictation(enabled, hotkey);
        if (enabled && res.ok && !res.registered) {
          showToast(`Hotkey ${hotkey.toUpperCase()} is in use by another app — try a different combo.`);
        }
      } catch {
        // Ignore if bridge not ready
      }
    }
    if (persist) {
      void updateSetting('cross_app_dictation_enabled', enabled).catch(() => {});
      void updateSetting('cross_app_dictation_hotkey', hotkey).catch(() => {});
    }
  }

  function toggleMusic() {
    if (!musicPlayer) return;
    const nextOn = musicPlayer.toggle();
    void updateSetting('music_on', nextOn).catch(() => {});
  }

  function setMusicEnabled(enabled: boolean) {
    musicPlayer?.configure({ on: enabled });
    void updateSetting('music_on', enabled).catch(() => {});
  }

  function setMusicShuffle(enabled: boolean) {
    musicPlayer?.configure({ shuffle: enabled });
    void updateSetting('music_shuffle', enabled).catch(() => {});
  }

  function setMusicVolume(vol: number) {
    musicPlayer?.configure({ volume: vol });
    void updateSetting('music_volume', vol).catch(() => {});
  }

  async function rescanMusic() {
    if (!musicPlayer) return;
    const count = await musicPlayer.scan();
    showToast(`Music folder rescanned — ${count} ${count === 1 ? 'song' : 'songs'} found.`);
  }

  async function syncSettingsFromBackend() {
    try {
      const res = await getSettings();
      const s = res.settings;
      if (isValidThemeKey(s.theme)) {
        selectTheme(s.theme, false);
      }
      if (typeof s.name === 'string' && s.name.trim()) {
        assistantName = s.name.trim();
      }
      if (typeof s.model === 'string' && s.model.trim()) {
        activeModel = s.model.trim();
      }
      if (typeof s.jelly === 'boolean') {
        jellyOn = s.jelly;
      }
      if (typeof s.poem_loop === 'boolean') {
        poemLoop = s.poem_loop;
      }
      if (typeof s.close_to_tray === 'boolean') {
        closeToTray = s.close_to_tray;
        void setCloseToTray(closeToTray).catch(() => {});
      }
      if (typeof s.bg_3d_shape === 'string' && ['emblem', 'aerogel', 'torus', 'wordmark'].includes(s.bg_3d_shape)) {
        morphShape = s.bg_3d_shape as MorphShape;
      }
      if (typeof s.bg_3d_scale === 'number' && Number.isFinite(s.bg_3d_scale)) {
        bg3dScale = Math.max(0.5, Math.min(2.0, s.bg_3d_scale));
      }
      if (typeof s.bg_3d_spread === 'number' && Number.isFinite(s.bg_3d_spread)) {
        bg3dSpread = Math.max(0.5, Math.min(2.5, s.bg_3d_spread));
      }
      if (typeof s.bg_3d_opacity === 'number' && Number.isFinite(s.bg_3d_opacity)) {
        bg3dOpacity = Math.max(0.15, Math.min(1.0, s.bg_3d_opacity));
      }
      if (typeof s.bg_3d_force_mode === 'string' && ['repel', 'attract', 'vortex'].includes(s.bg_3d_force_mode)) {
        forceMode = s.bg_3d_force_mode as ForceMode;
      }
      if (typeof s.bg_3d_force_radius === 'number' && Number.isFinite(s.bg_3d_force_radius)) {
        forceRadius = Math.max(45, Math.min(190, Math.round(s.bg_3d_force_radius)));
      }
      if (typeof s.bg_3d_auto_morph === 'boolean') {
        autoMorph = s.bg_3d_auto_morph;
      }
      const persistedMode: Bg3dMode =
        typeof s.bg_3d_mode === 'string' && ['juno_3d', 'custom_shape', 'none'].includes(s.bg_3d_mode)
          ? (s.bg_3d_mode as Bg3dMode)
          : s.particles_3d_enabled === false
            ? 'none'
            : 'juno_3d';
      changeBg3dMode(persistedMode, false);
      particleCtrl?.setVisualOptions({
        mode: persistedMode,
        shape: morphShape,
        scale: bg3dScale,
        spread: bg3dSpread,
        opacity: bg3dOpacity,
        forceMode,
        forceRadius,
        autoMorph
      });
      if (typeof s.musescore_exe_path === 'string') {
        musescoreExePath = s.musescore_exe_path;
      }
      if (typeof s.tts_rate === 'number' && Number.isFinite(s.tts_rate)) {
        ttsRate = Math.max(0.6, Math.min(1.6, s.tts_rate));
      }
      if (typeof s.voice_device === 'string' && ['auto', 'cuda', 'cpu'].includes(s.voice_device)) {
        voiceDevicePref = s.voice_device as VoiceDevicePreference;
      }
      if (typeof s.cross_app_dictation_hotkey === 'string' && s.cross_app_dictation_hotkey.trim()) {
        crossAppDictationHotkey = s.cross_app_dictation_hotkey.trim().toLowerCase();
      }
      if (typeof s.cross_app_dictation_enabled === 'boolean') {
        crossAppDictationEnabled = s.cross_app_dictation_enabled;
        if (desktopMode) {
          void configureCrossAppDictation(crossAppDictationEnabled, crossAppDictationHotkey).catch(() => {});
        }
      }
      if (s.grain === false) {
        grainPref = 'off';
      }
      musicPlayer?.configure({
        volume: typeof s.music_volume === 'number' ? s.music_volume : 0.35,
        shuffle: Boolean(s.music_shuffle),
        on: Boolean(s.music_on)
      });
    } catch {
      // Fallback to local defaults
    }
  }

  function handleKeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'q') {
      e.preventDefault();
      openExitModal();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'm') {
      e.preventDefault();
      if (voiceOrbOpen) {
        voiceOrbOpen = false;
      } else {
        openVoiceOrb({ mode: 'dictate' });
      }
      return;
    }
    if (e.key === 'Escape') {
      if (exitModalOpen) {
        exitModalOpen = false;
        return;
      }
      if (voiceOrbOpen) {
        voiceOrbOpen = false;
        return;
      }
      themeDrawerOpen = false;
      settingsDrawerOpen = false;
      return;
    }
    const active = document.activeElement as HTMLElement | null;
    const target = e.target as HTMLElement | null;
    const tag = (active?.tagName || target?.tagName || '').toUpperCase();
    if (
      tag === 'INPUT' ||
      tag === 'TEXTAREA' ||
      tag === 'SELECT' ||
      active?.isContentEditable ||
      target?.isContentEditable
    ) {
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (page === 'study' && ['1', '2', '3', '4'].includes(e.key)) return;

    if (e.key === '1') navigate('landing');
    else if (e.key === '2') navigate('chat');
    else if (e.key === '3') navigate('workspace');
    else if (e.key === '4') navigate('word');
    else if (e.key === '5') navigate('slides');
    else if (e.key === '6') navigate('translator');
    else if (e.key === '7') navigate('gallery');
    else if (e.key === '9') navigate('about');
  }

  onMount(() => {
    applyThemeToDom(themeKey);
    destroyScheduler = engineScheduler.init();
    engineScheduler.setActivePage(page);

    if (particles3dEnabled) {
      void mountVisualEngines();
    }
    destroyJelly = createJellyPhysics(() => jellyOn);
    musicPlayer = new JunoMusicPlayer();
    unsubMusic = musicPlayer.subscribe((snap) => {
      musicSnap = snap;
      engineScheduler.setPlaybackActive('music', snap.playing);
    });
    unregMusicStop = engineScheduler.registerAudioStopper(() => {
      musicPlayer?.pauseForBackground();
    });
    const onNativeExitReq = () => openExitModal();
    const onOpenVoiceOrbEvt = (ev: Event) => {
      const detail = (ev as CustomEvent<{
        mode?: 'dictate' | 'tts';
        crossApp?: boolean;
        autoStart?: boolean;
        autoStartTts?: boolean;
        text?: string;
      }>).detail;
      openVoiceOrb(detail);
    };
    const onNavigateStudio = (ev: Event) => {
      const detail = (ev as CustomEvent<{ page?: PageId }>).detail;
      if (detail?.page) navigate(detail.page);
    };
    const onFocusIn = (ev: FocusEvent) => {
      const el = ev.target as HTMLElement | null;
      if (!el || el.closest('.orb-modal')) return;
      const tag = el.tagName.toUpperCase();
      if (tag === 'TEXTAREA' || tag === 'INPUT' || el.isContentEditable) {
        lastEditableTarget = el;
      }
    };
    const onSelectionChange = () => {
      const sel = window.getSelection();
      if (!sel || sel.rangeCount === 0) return;
      const anchorNode = sel.anchorNode;
      const hostEl =
        anchorNode instanceof HTMLElement
          ? anchorNode
          : anchorNode?.parentElement ?? null;
      if (!hostEl || hostEl.closest('.orb-modal')) return;
      const editable = hostEl.closest('[contenteditable="true"]') as HTMLElement | null;
      if (editable) {
        lastEditableTarget = editable;
        try {
          lastEditableRange = sel.getRangeAt(0).cloneRange();
        } catch {
          // ignore
        }
      }
    };
    const onWindowBlur = () => {
      document.body.classList.add('juno-unfocused');
    };
    const onWindowFocus = () => {
      document.body.classList.toggle('juno-unfocused', document.hidden);
    };
    const onVisBodySync = () => {
      document.body.classList.toggle(
        'juno-unfocused',
        document.hidden || (typeof document.hasFocus === 'function' && !document.hasFocus())
      );
    };
    onVisBodySync();
    window.addEventListener('blur', onWindowBlur);
    window.addEventListener('focus', onWindowFocus);
    document.addEventListener('visibilitychange', onVisBodySync);
    window.addEventListener('keydown', handleKeydown);
    window.addEventListener('juno:request-exit', onNativeExitReq);
    window.addEventListener('juno:open-voice-orb', onOpenVoiceOrbEvt);
    window.addEventListener('juno:navigate-studio', onNavigateStudio);
    document.addEventListener('focusin', onFocusIn);
    document.addEventListener('selectionchange', onSelectionChange);

    desktopMode = isDesktopRuntime();

    const syncDesktopWindowState = async () => {
      desktopMode = desktopMode || isDesktopRuntime();
      try {
        const ws = await getWindowState();
        if (ws.mode === 'desktop') desktopMode = true;
        trayActive = Boolean(ws.tray_active);
        if (typeof ws.close_to_tray === 'boolean') {
          closeToTray = ws.close_to_tray;
        }
      } catch {
        // Ignore transient bridge errors
      }
    };

    const onPyWebViewReady = () => {
      void syncDesktopWindowState();
    };
    window.addEventListener('pywebviewready', onPyWebViewReady);

    void (async () => {
      // Load local settings, shutdown session token & music immediately without waiting on Ollama probe
      await syncSettingsFromBackend();
      void fetchSystemSessionToken().catch(() => {});
      await musicPlayer?.scan();
    })();

    void (async () => {
      await syncDesktopWindowState();
      try {
        const [h, v] = await Promise.all([getHealth(), getVoiceStatus()]);
        health = h;
        desktopMode = desktopMode || h.mode === 'desktop';
        voiceStatus = v;
      } catch {
        // Offline / standalone fallback
      }
    })();

    void getOllamaModels()
      .then((m) => {
        ollamaOnline = m.online;
        ollamaModels = m.models;
      })
      .catch(() => {});

    // Gentle reminder notification poll for in-app banner parity in Web mode
    reminderPollTimer = setInterval(() => {
      if (document.hidden) return;
      void getReminderNotifications()
        .then((res) => {
          for (const ev of res.notifications) {
            if (!seenReminderIds.has(ev.id)) {
              seenReminderIds.add(ev.id);
              showToast(`Reminder: ${ev.title} (${ev.due_at.replace('T', ' ')})`);
            }
          }
        })
        .catch(() => {});
    }, 15000);

    return () => {
      window.removeEventListener('blur', onWindowBlur);
      window.removeEventListener('focus', onWindowFocus);
      document.removeEventListener('visibilitychange', onVisBodySync);
      document.body.classList.remove('juno-unfocused');
      window.removeEventListener('pywebviewready', onPyWebViewReady);
      window.removeEventListener('juno:request-exit', onNativeExitReq);
      window.removeEventListener('juno:open-voice-orb', onOpenVoiceOrbEvt);
      window.removeEventListener('juno:navigate-studio', onNavigateStudio);
      document.removeEventListener('focusin', onFocusIn);
      document.removeEventListener('selectionchange', onSelectionChange);
    };
  });

  onDestroy(() => {
    window.removeEventListener('keydown', handleKeydown);
    teardownVisualEngines();
    destroyScheduler?.();
    unregMusicStop?.();
    destroyJelly?.();
    unsubMusic?.();
    musicPlayer?.destroy();
    if (toastTimer) clearTimeout(toastTimer);
    if (reminderPollTimer) clearInterval(reminderPollTimer);
    for (const t of settingSaveTimers.values()) clearTimeout(t);
    settingSaveTimers.clear();
  });
</script>

<!-- 1. Persistent Deep Space Cosmos + Theme Motion + Dual-Layer Film Grain -->
<div class="space-cosmos" aria-hidden="true"></div>
<div class="swiss-grid" aria-hidden="true"></div>
{#if particles3dEnabled && page !== 'gallery'}
  {#if effectiveBgMode === 'aurora'}
    <div id="auroraLayer" aria-hidden="true"><i></i><i></i><i></i></div>
  {/if}
  {#if effectiveBgMode === 'waves'}
    <div id="wavesLayer" aria-hidden="true">
      <div class="juno-wave w1"></div>
      <div class="juno-wave w2"></div>
      <div class="juno-wave w3"></div>
      <div class="juno-wave w4"></div>
    </div>
  {/if}
  <canvas id="ambientCanvas" bind:this={ambientCanvas} aria-hidden="true"></canvas>
{/if}
{#if grainOpacity > 0 && page !== 'gallery'}
  <div id="grainLayer" style="opacity: {grainOpacity};" aria-hidden="true"></div>
{/if}

<!-- 2. Persistent Dynamic 3D Clam & Pearl Particle Stage (unmounted completely when particles_3d_enabled=false) -->
{#if particles3dEnabled}
  <canvas id="particleStage" bind:this={particleCanvas} aria-label="Interactive 3D Juno Clam and Pearl Particle Field"></canvas>
{/if}

<!-- 3. Frameless Desktop / Web Top Titlebar -->
<header class="pc-titlebar pywebview-drag-region">
  <div class="tb-left pywebview-no-drag">
    <button type="button" class="brand-btn" onclick={() => navigate('landing')}>
      <span class="brand-badge hairline-all">
        <JunoLogo size={18} />
      </span>
      <span class="brand-name font-juno-serif">{assistantName}</span>
    </button>

    <span class="mode-tag hairline-all">
      {desktopMode ? 'PC App' : 'Web · localhost:8000'}
    </span>
  </div>

  <div class="tb-center">
    <span class="status-dot" class:online={ollamaOnline}></span>
    <span>{PAGE_LABELS[page]}</span>
  </div>

  <div class="tb-right pywebview-no-drag">
    {#if !(page === 'landing' && commandPanelSettings.enabled)}
      <button
        type="button"
        class="tb-pill hairline-all"
        onclick={() => {
          themeDrawerOpen = !themeDrawerOpen;
          settingsDrawerOpen = false;
        }}
        title="Switch Juno theme"
      >
        <span class="swatch-dot" style="background: {activeTheme.brand};"></span>
        <span class="swatch-name">{activeTheme.name}</span>
      </button>

      <button
        type="button"
        class="tb-icon hairline-all"
        class:orb-active={voiceOrbOpen}
        onclick={() => (voiceOrbOpen ? (voiceOrbOpen = false) : openVoiceOrb({ mode: 'dictate' }))}
        title="Juno Orb · Speak & Write / Offline TTS (Ctrl+Shift+M)"
        aria-label="Open Juno Orb Voice and TTS Modal"
      >
        🎙
      </button>

      <button
        type="button"
        data-music-toggle
        class="tb-icon hairline-all"
        class:music-playing={musicSnap.playing}
        onclick={toggleMusic}
        title={musicSnap.on ? `${musicSnap.statusNote} (click to turn off)` : 'Music is off (click to turn on)'}
        aria-label="Toggle background music"
      >
        ♪
      </button>

      <button
        type="button"
        class="tb-icon hairline-all"
        onclick={() => {
          settingsDrawerOpen = !settingsDrawerOpen;
          themeDrawerOpen = false;
          if (settingsDrawerOpen) {
            void getVoiceStatus().then((vs) => (voiceStatus = vs)).catch(() => {});
          }
        }}
        title="Settings"
        aria-label="Settings"
      >
        ⚙
      </button>
    {/if}

    {#if desktopMode}
      <div class="win-controls">
        <button type="button" class="win-ctrl" onclick={minimizeWindow} title="Minimize">—</button>
        <button type="button" class="win-ctrl" onclick={toggleMaximizeWindow} title="Maximize / Restore">□</button>
        <button
          type="button"
          class="win-ctrl close"
          onclick={openExitModal}
          title="Exit Juno"
        >×</button>
      </div>
    {/if}
  </div>
</header>

<!-- 10-Theme Frosted Raindrop Drawer -->
{#if themeDrawerOpen}
  <div class="drawer-pos theme-drawer-pos">
    <div class="aerogel-rain drawer-card">
      <div class="drawer-head hairline-b">
        <span class="drawer-title font-juno-serif">Themes</span>
        <button type="button" class="close-pill hairline-all" onclick={() => (themeDrawerOpen = false)}>Close</button>
      </div>
      <div class="theme-grid">
        {#each THEME_ORDER as key}
          {@const t = THEMES[key]}
          <button
            type="button"
            class="theme-chip hairline-all"
            class:active={themeKey === key}
            onclick={() => {
              selectTheme(key, true);
              themeDrawerOpen = false;
            }}
          >
            <span
              class="chip-orb"
              style="background: radial-gradient(circle at 35% 35%, {t.accent}, {t.brand} 60%, {t.bg} 100%);"
            ></span>
            <span class="chip-name">{t.name}{#if t.grain}<small>·grain</small>{/if}</span>
          </button>
        {/each}
      </div>
    </div>
  </div>
{/if}

<!-- Reusable Liquid Glass Settings Sections (used in both Command Panel Hero Menu and non-Landing Settings Drawer) -->
{#snippet allSettingsSections()}
  <!-- Section 1: General & Model / Ollama -->
  <section class="cmd-set-card">
    <span class="cmd-set-title font-juno-serif">General &amp; Model</span>
    <label class="set-field">
      <span>Assistant name</span>
      <input
        type="text"
        bind:value={assistantName}
        onchange={() => updateSetting('name', assistantName.trim() || 'Juno')}
        class="set-input inner-fill"
      />
    </label>
    <label class="set-field">
      <span>Ollama model</span>
      <input
        type="text"
        list="ollamaModelList"
        bind:value={activeModel}
        onchange={() => updateSetting('model', activeModel.trim() || 'qwen3:4b')}
        class="set-input inner-fill"
      />
      <datalist id="ollamaModelList">
        {#each ollamaModels as m}
          <option value={m}></option>
        {/each}
      </datalist>
    </label>
    <label class="set-row">
      <span>Jelly spring physics</span>
      <input
        type="checkbox"
        checked={jellyOn}
        onchange={(e) => changeJelly((e.currentTarget as HTMLInputElement).checked)}
      />
    </label>
    {#if desktopMode && trayActive}
      <label class="set-row">
        <span>Offer Minimize to Tray on exit</span>
        <input
          type="checkbox"
          checked={closeToTray}
          onchange={(e) => changeCloseToTray((e.currentTarget as HTMLInputElement).checked)}
        />
      </label>
    {/if}
    <label class="set-field">
      <span>MuseScore 4 Path (Optional)</span>
      <input
        type="text"
        bind:value={musescoreExePath}
        onchange={() => {
          void updateSetting('musescore_exe_path', musescoreExePath.trim()).catch((err) => {
            showToast(err instanceof Error ? err.message : 'Invalid MuseScore executable path.');
            void syncSettingsFromBackend();
          });
        }}
        placeholder="Optional path to MuseScore4.exe"
        class="set-input inner-fill"
      />
    </label>
  </section>

  <!-- Section 2: Command Panel -->
  <section class="cmd-set-card">
    <span class="cmd-set-title font-juno-serif">Command Panel</span>
    <label class="set-row">
      <span>Show Command Panel</span>
      <input
        type="checkbox"
        checked={commandPanelSettings.enabled}
        onchange={(e) => updateCommandPanelSettings({ enabled: (e.currentTarget as HTMLInputElement).checked })}
      />
    </label>
    <label class="set-row">
      <span>Panel Style</span>
      <select
        value={commandPanelSettings.panelStyle}
        disabled={!commandPanelSettings.enabled}
        onchange={(e) =>
          updateCommandPanelSettings({
            panelStyle: (e.currentTarget as HTMLSelectElement).value as CommandPanelStyle
          })}
        class="set-sel inner-fill"
      >
        <option value="liquid_waves">Liquid Waves</option>
        <option value="empty_glass">Empty Glass</option>
      </select>
    </label>
    <label class="set-row">
      <span>Tile Gap ({commandPanelSettings.tileGap}px)</span>
      <input
        type="range"
        min="4"
        max="18"
        step="1"
        disabled={!commandPanelSettings.enabled}
        value={commandPanelSettings.tileGap}
        oninput={(e) =>
          updateCommandPanelSettings({ tileGap: Number((e.currentTarget as HTMLInputElement).value) })}
        class="juno-slider vol-slider"
      />
    </label>
    <label class="set-row">
      <span>Transition Style</span>
      <select
        value={commandPanelSettings.transitionStyle}
        disabled={!commandPanelSettings.enabled}
        onchange={(e) =>
          updateCommandPanelSettings({
            transitionStyle: (e.currentTarget as HTMLSelectElement).value as CommandPanelTransition
          })}
        class="set-sel inner-fill"
      >
        <option value="panes">Glass Panes</option>
        <option value="ease">Ease In-Out</option>
      </select>
    </label>
    <div class="set-row">
      <span>Time Format</span>
      <div class="seg-toggle" role="group" aria-label="Time format">
        <button
          type="button"
          class="seg-btn"
          class:is-on={commandPanelSettings.timeFormat === '12h'}
          disabled={!commandPanelSettings.enabled}
          onclick={() => updateCommandPanelSettings({ timeFormat: '12h' })}
        >
          12-hour
        </button>
        <button
          type="button"
          class="seg-btn"
          class:is-on={commandPanelSettings.timeFormat === '24h'}
          disabled={!commandPanelSettings.enabled}
          onclick={() => updateCommandPanelSettings({ timeFormat: '24h' })}
        >
          24-hour
        </button>
      </div>
    </div>
    <div class="set-row">
      <span>Battery Wave</span>
      <div class="seg-toggle" role="group" aria-label="Battery wave behavior">
        <button
          type="button"
          class="seg-btn"
          class:is-on={commandPanelSettings.batteryWaveMode === 'reactive'}
          disabled={!commandPanelSettings.enabled || commandPanelSettings.panelStyle !== 'liquid_waves'}
          title="Wave height reacts to live battery level, charging state, and Pomodoro countdown"
          onclick={() => updateCommandPanelSettings({ batteryWaveMode: 'reactive' })}
        >
          Reactive
        </button>
        <button
          type="button"
          class="seg-btn"
          class:is-on={commandPanelSettings.batteryWaveMode === 'static'}
          disabled={!commandPanelSettings.enabled || commandPanelSettings.panelStyle !== 'liquid_waves'}
          title="Keep the classic fixed-height ambient wave level"
          onclick={() => updateCommandPanelSettings({ batteryWaveMode: 'static' })}
        >
          Static
        </button>
      </div>
    </div>
    <label class="set-row">
      <span>Live Waves</span>
      <input
        type="checkbox"
        disabled={!commandPanelSettings.enabled}
        checked={commandPanelSettings.liveWaves}
        onchange={(e) => updateCommandPanelSettings({ liveWaves: (e.currentTarget as HTMLInputElement).checked })}
      />
    </label>
    <label class="set-row">
      <span>Pane Transitions</span>
      <input
        type="checkbox"
        disabled={!commandPanelSettings.enabled}
        checked={commandPanelSettings.paneTransitions}
        onchange={(e) =>
          updateCommandPanelSettings({ paneTransitions: (e.currentTarget as HTMLInputElement).checked })}
      />
    </label>
    <label class="set-row">
      <span>Tile Reactions &amp; Hover Sheen</span>
      <input
        type="checkbox"
        disabled={!commandPanelSettings.enabled}
        checked={commandPanelSettings.tileReactions}
        onchange={(e) =>
          updateCommandPanelSettings({ tileReactions: (e.currentTarget as HTMLInputElement).checked })}
      />
    </label>
    <label class="set-row">
      <span>Liquid Theme Flow</span>
      <input
        type="checkbox"
        disabled={!commandPanelSettings.enabled}
        checked={commandPanelSettings.liquidThemeFlow}
        onchange={(e) =>
          updateCommandPanelSettings({ liquidThemeFlow: (e.currentTarget as HTMLInputElement).checked })}
      />
    </label>
  </section>

  <!-- Section 3: Appearance & Themes -->
  <section class="cmd-set-card">
    <span class="cmd-set-title font-juno-serif">Appearance &amp; Themes</span>
    <div class="cmd-theme-grid">
      {#each THEME_ORDER as key}
        {@const t = THEMES[key]}
        <button
          type="button"
          class="cmd-theme-btn"
          class:active={themeKey === key}
          onclick={() => selectTheme(key, true)}
        >
          <span
            class="cmd-theme-dot"
            style="background: radial-gradient(circle at 35% 35%, {t.accent}, {t.brand} 60%, {t.bg} 100%);"
          ></span>
          <span class="cmd-theme-lbl">{t.name}</span>
        </button>
      {/each}
    </div>
    <label class="set-row">
      <span>Film grain</span>
      <select
        value={grainPref}
        onchange={(e) => changeGrain((e.currentTarget as HTMLSelectElement).value as typeof grainPref)}
        class="set-sel inner-fill"
      >
        <option value="auto">Theme default</option>
        <option value="off">Off</option>
        <option value="soft">Soft</option>
        <option value="strong">Strong</option>
      </select>
    </label>
    <label class="set-row">
      <span>Background motion</span>
      <select
        value={bgModePref}
        onchange={(e) => changeBgMode((e.currentTarget as HTMLSelectElement).value as typeof bgModePref)}
        class="set-sel inner-fill"
      >
        <option value="follow">Follow theme</option>
        <option value="waves">Drifting waves</option>
        <option value="aurora">Aurora ribbons</option>
        <option value="stars">Twinkling starfield</option>
        <option value="rain">Raining Paris</option>
        <option value="lanterns">Lantern embers</option>
        <option value="petals">Cherry petals</option>
        <option value="off">Off</option>
      </select>
    </label>
  </section>

  <!-- Section 4: Background 3D -->
  <section class="cmd-set-card">
    <MorphView
      mode={bg3dMode}
      shape={morphShape}
      scale={bg3dScale}
      spread={bg3dSpread}
      opacity={bg3dOpacity}
      {forceMode}
      {forceRadius}
      {autoMorph}
      onMode={(m) => changeBg3dMode(m, true)}
      onShape={(s) => changeBg3dShape(s, true)}
      onScale={(v) => changeBg3dScale(v, true)}
      onSpread={(v) => changeBg3dSpread(v, true)}
      onOpacity={(v) => changeBg3dOpacity(v, true)}
      onForceMode={(m) => changeBg3dForceMode(m, true)}
      onForceRadius={(r) => changeBg3dForceRadius(r, true)}
      onToggleAuto={() => toggleBg3dAutoMorph(true)}
      onReset={resetBg3dDefaults}
    />
  </section>

  <!-- Section 5: Poem & Background Music -->
  <section class="cmd-set-card">
    <span class="cmd-set-title font-juno-serif">Poem &amp; Audio</span>
    <label class="set-row">
      <span>Play poem in a loop</span>
      <input
        type="checkbox"
        checked={poemLoop}
        onchange={(e) => changePoemLoop((e.currentTarget as HTMLInputElement).checked)}
      />
    </label>
    <label class="set-row">
      <span>Background music</span>
      <input
        type="checkbox"
        checked={musicSnap.on}
        onchange={(e) => setMusicEnabled((e.currentTarget as HTMLInputElement).checked)}
      />
    </label>
    <label class="set-row">
      <span>Shuffle tracks</span>
      <input
        type="checkbox"
        checked={musicSnap.shuffle}
        onchange={(e) => setMusicShuffle((e.currentTarget as HTMLInputElement).checked)}
      />
    </label>
    <label class="set-row">
      <span>Volume ({Math.round(musicSnap.volume * 100)}%)</span>
      <input
        type="range"
        min="0"
        max="1"
        step="0.01"
        value={musicSnap.volume}
        oninput={(e) => setMusicVolume(Number((e.currentTarget as HTMLInputElement).value))}
        class="juno-slider vol-slider"
      />
    </label>
    <p class="music-status">{musicSnap.statusNote}</p>
    <div class="music-btns">
      <button
        type="button"
        class="close-pill hairline-all"
        disabled={musicSnap.tracks.length < 2 || !musicSnap.on}
        onclick={() => musicPlayer?.next()}
      >
        Next song
      </button>
      <button type="button" class="close-pill hairline-all" onclick={rescanMusic}>
        Rescan ({musicSnap.tracks.length})
      </button>
    </div>
  </section>

  <!-- Section 6: Voice & Offline TTS -->
  <section class="cmd-set-card">
    <span class="cmd-set-title font-juno-serif">Voice &amp; Offline TTS</span>
    <label class="set-row">
      <span>Voice compute mode</span>
      <select
        value={voiceDevicePref}
        onchange={(e) => void changeVoiceDevice((e.currentTarget as HTMLSelectElement).value as VoiceDevicePreference)}
        class="set-sel inner-fill"
      >
        <option value="auto">Auto (GPU if available)</option>
        <option value="cuda">GPU (CUDA)</option>
        <option value="cpu">CPU Only</option>
      </select>
    </label>
    <div class="set-row voice-compute-row">
      <span class="voice-status-pill hairline-all">
        {(voiceStatus?.active_device ?? voiceStatus?.device ?? 'cpu').toUpperCase()} · {voiceStatus?.model_warm ? 'Warm' : 'Idle'}
      </span>
      <button
        type="button"
        class="close-pill hairline-all"
        disabled={!voiceStatus?.model_warm || voiceUnloading}
        onclick={() => void handleUnloadVoiceModels()}
        title="Immediately unload warm Whisper/Piper models to free VRAM/RAM"
      >
        {voiceUnloading ? 'Unloading…' : 'Unload Model'}
      </button>
    </div>
    <label class="set-row">
      <span>Read-aloud speed ({ttsRate.toFixed(2)}×)</span>
      <input
        type="range"
        min="0.6"
        max="1.6"
        step="0.05"
        value={ttsRate}
        oninput={(e) => changeTtsRate(Number((e.currentTarget as HTMLInputElement).value), true)}
        class="juno-slider vol-slider"
      />
    </label>
    {#if desktopMode}
      <label class="set-row">
        <span>Cross-App Dictation (opt-in)</span>
        <input
          type="checkbox"
          checked={crossAppDictationEnabled}
          onchange={(e) => void changeCrossAppDictation((e.currentTarget as HTMLInputElement).checked)}
        />
      </label>
      <label class="set-row">
        <span>Global hotkey</span>
        <select
          value={crossAppDictationHotkey}
          disabled={!crossAppDictationEnabled}
          onchange={(e) =>
            void changeCrossAppDictation(
              crossAppDictationEnabled,
              (e.currentTarget as HTMLSelectElement).value
            )}
          class="set-sel inner-fill"
        >
          <option value="ctrl+alt+space">Ctrl + Alt + Space</option>
          <option value="ctrl+shift+space">Ctrl + Shift + Space</option>
          <option value="alt+shift+space">Alt + Shift + Space</option>
          <option value="ctrl+alt+j">Ctrl + Alt + J</option>
          <option value="ctrl+shift+d">Ctrl + Shift + D</option>
        </select>
      </label>
    {/if}
    <button
      type="button"
      class="close-pill hairline-all"
      onclick={() => openVoiceOrb({ mode: 'dictate' })}
    >
      Open Juno Voice Orb (Ctrl+Shift+M)
    </button>
  </section>

  <!-- Section 7: System -->
  <section class="cmd-set-card">
    <span class="cmd-set-title font-juno-serif">System</span>
    <button type="button" class="exit-settings-btn hairline-all" onclick={openExitModal}>
      ⏻ Exit Juno
    </button>
  </section>
{/snippet}

<!-- Settings Drawer (non-Landing views or when Command Panel is toggled Off) -->
{#if settingsDrawerOpen}
  <aside class="drawer-pos settings-drawer-pos">
    <div class="aerogel-rain drawer-card">
      <div class="drawer-head hairline-b">
        <h2 class="drawer-title font-juno-serif">Settings</h2>
        <button type="button" class="close-pill hairline-all" onclick={() => (settingsDrawerOpen = false)}>Close</button>
      </div>

      <div class="settings-body">
        {@render allSettingsSections()}
      </div>
    </div>
  </aside>
{/if}

<!-- 4. Slim Left Desktop Icon Rail (hidden when Gallery Zen Mode is active) -->
{#if !(page === 'gallery' && galleryZen)}
<aside class="pc-rail">
  <nav class="rail-nav" aria-label="Primary navigation">
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'landing'} onclick={() => navigate('landing')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 10.5L12 3l9 7.5V20a1 1 0 01-1 1h-5.5v-6.5h-5V21H4a1 1 0 01-1-1v-9.5z" /></svg>
      <span>Home</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'chat'} onclick={() => navigate('chat')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 10h8M8 14h5m-9 6l2.2-3.3A8 8 0 1112 20a8.1 8.1 0 01-3.8-.95L4 20z" /></svg>
      <span>Chat</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'workspace'} onclick={() => navigate('workspace')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h10M4 18h14" /></svg>
      <span>Work</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'word'} onclick={() => navigate('word')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 3h9l5 5v13a1 1 0 01-1 1H6a1 1 0 01-1-1V4a1 1 0 011-1zm8 1v5h5M8 13h8M8 17h6" /></svg>
      <span>Word</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'slides'} onclick={() => navigate('slides')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="12" rx="2" /><path stroke-linecap="round" stroke-linejoin="round" d="M8 20h8M12 16v4" /></svg>
      <span>Slides</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'study'} onclick={() => navigate('study')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><rect x="4" y="5" width="14" height="11" rx="2" /><path stroke-linecap="round" stroke-linejoin="round" d="M8 19h10a2 2 0 002-2V9" /></svg>
      <span>Study</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'piano'} onclick={() => navigate('piano')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2" /><path stroke-linecap="round" stroke-linejoin="round" d="M8 5v8M12 5v8M16 5v8M9 13v6M15 13v6" /></svg>
      <span>Piano</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'translator'} onclick={() => navigate('translator')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 5h8m-4-2v2m2 0c-.6 4.2-3 7.5-6 9.5m2-5c1.5 2.4 3.5 4.3 5.5 5.5m2.5 4l3.5-9 3.5 9m-5.8-3h4.6" /></svg>
      <span>Translate</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'gallery'} onclick={() => navigate('gallery')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="9" cy="10" r="1.5" /><path stroke-linecap="round" stroke-linejoin="round" d="M21 16l-5-5-6 6-3-3-4 4" /></svg>
      <span>Juno Gallery</span>
    </button>
    <button type="button" class="nav-pill-btn rail-btn" class:active={page === 'about'} onclick={() => navigate('about')}>
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 16v-4m0-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
      <span>About</span>
    </button>
  </nav>

  <div class="rail-footer">
    <button
      type="button"
      class="nav-pill-btn rail-btn rail-exit-btn"
      onclick={openExitModal}
      title="Exit Juno (Ctrl+Q)"
    >
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 3v9m5.65-6.65a8 8 0 11-11.3 0" /></svg>
      <span>Exit</span>
    </button>
    <div class="rail-ver">v2.0<br />{desktopMode ? 'PC' : 'WEB'}</div>
  </div>
</aside>
{/if}

<!-- Mobile Sub-Nav -->
<nav class="mobile-subnav" aria-label="Mobile navigation">
  {#each (['landing', 'chat', 'workspace', 'word', 'slides', 'study', 'piano', 'translator', 'gallery', 'about'] as PageId[]) as p}
    <button type="button" class="nav-pill-btn mob-btn" class:active={page === p} onclick={() => navigate(p)}>
      {p === 'landing' ? 'Home' : p === 'gallery' ? 'Juno Gallery' : p.charAt(0).toUpperCase() + p.slice(1)}
    </button>
  {/each}
</nav>

<!-- 5. Main Active View (secondary studio views are code-split dynamically) -->
<main class="pc-shell-main">
  {#if page === 'landing'}
    <HomeView
      {assistantName}
      {themeKey}
      {commandPanelSettings}
      {desktopMode}
      {poemLoop}
      {musicSnap}
      {musicPlayer}
      {voiceOrbOpen}
      onToggleMusic={toggleMusic}
      onSetMusicShuffle={setMusicShuffle}
      onSetMusicVolume={setMusicVolume}
      onRescanMusic={rescanMusic}
      onOpenVoiceOrb={() => (voiceOrbOpen ? (voiceOrbOpen = false) : openVoiceOrb({ mode: 'dictate' }))}
      onCycleTheme={cycleNextTheme}
      onNotify={showToast}
      settingsContent={allSettingsSections}
      onOpenSettings={() => {
        themeDrawerOpen = false;
        void getVoiceStatus().then((vs) => (voiceStatus = vs)).catch(() => {});
      }}
      onNavigate={navigate}
    />
  {:else if page === 'chat'}
    {#await import('./components/ChatView.svelte') then { default: ChatView }}
      <ChatView
        {assistantName}
        {activeModel}
        {handoffPrompt}
        onNavigate={navigate}
        onNotify={showToast}
        onWorkspaceMutated={() => (workspaceRefresh += 1)}
      />
    {/await}
  {:else if page === 'workspace'}
    {#await import('./components/WorkspaceView.svelte') then { default: WorkspaceView }}
      <WorkspaceView {themeKey} refreshSignal={workspaceRefresh} onNotify={showToast} />
    {/await}
  {:else if page === 'word'}
    {#await import('./components/DocumentStudioView.svelte') then { default: DocumentStudioView }}
      <DocumentStudioView
        onAskAi={(text) => {
          handoffPrompt = { text, mode: 'editor', id: Date.now() };
          navigate('chat');
        }}
        onNotify={(msg) => showToast(msg)}
      />
    {/await}
  {:else if page === 'slides'}
    {#await import('./components/SlidesStudioView.svelte') then { default: SlidesStudioView }}
      <SlidesStudioView
        {themeKey}
        onAskAi={(text) => {
          handoffPrompt = { text, mode: 'editor', id: Date.now() };
          navigate('chat');
        }}
        onNotify={(msg) => showToast(msg)}
      />
    {/await}
  {:else if page === 'study'}
    {#await import('./components/StudyView.svelte') then { default: StudyView }}
      <StudyView
        onAskAi={(text) => {
          handoffPrompt = { text, mode: 'friend', id: Date.now() };
          navigate('chat');
        }}
        onNotify={(msg) => showToast(msg)}
      />
    {/await}
  {:else if page === 'piano'}
    {#await import('./components/PianoStudioView.svelte') then { default: PianoStudioView }}
      <PianoStudioView
        {themeKey}
        onNotify={(msg) => showToast(msg)}
        onMusicSaved={() => void musicPlayer?.scan()}
      />
    {/await}
  {:else if page === 'translator'}
    {#await import('./components/TranslatorView.svelte') then { default: TranslatorView }}
      <TranslatorView
        onPolishInChat={(text) => {
          handoffPrompt = { text, mode: 'translate_polish', id: Date.now() };
          navigate('chat');
        }}
        onNotify={(msg) => showToast(msg)}
      />
    {/await}
  {:else if page === 'gallery'}
    {#await import('./components/GalleryView.svelte') then { default: GalleryView }}
      <GalleryView
        {themeKey}
        onZenChange={(z) => (galleryZen = z)}
        onNotify={(msg) => showToast(msg)}
      />
    {/await}
  {:else}
    <AboutView
      onNavigate={navigate}
      onOpenThemes={() => {
        themeDrawerOpen = true;
        settingsDrawerOpen = false;
      }}
      onOpen3dSettings={() => {
        settingsDrawerOpen = true;
        themeDrawerOpen = false;
      }}
    />
  {/if}
</main>

<!-- 6. Bottom Status Bar -->
<footer class="pc-statusbar">
  <div class="sb-left">
    <span class="sb-item">
      <span class="status-dot" class:online={ollamaOnline}></span>
      Ollama · <strong>{activeModel}</strong>
    </span>
    <span class="sb-sep">|</span>
    <span class="sb-item">SQLite {health?.db_pragmas.journal_mode?.toUpperCase() ?? 'WAL'} · <strong>juno.db</strong></span>
    <span class="sb-sep">|</span>
    <span class="sb-item">
      Voice · <strong>{voiceStatus?.available ? `faster-whisper (${voiceStatus.device.toUpperCase()} ${voiceStatus.compute_type})` : 'faster-whisper (CPU)'}</strong>
    </span>
  </div>
  <div class="sb-right">
    {#if desktopMode && trayActive}
      <span class="sb-badge hairline-all">Tray Active</span>
    {/if}
    <span class="sb-badge hairline-all">{desktopMode ? 'pywebview · FastAPI' : 'HTTP · SSE'}</span>
  </div>
</footer>

<!-- 7. Toast & 1-Click Undo AI Action Banner -->
{#if toast}
  <div class="toast-wrap" role="status" aria-live="polite">
    <div class="aerogel-rain toast-card">
      <span>{toast.msg}</span>
      {#if toast.undoId}
        <button type="button" class="undo-btn" onclick={handleUndoToast}>Undo</button>
      {/if}
    </div>
  </div>
{/if}

<!-- 7.5 Floating Juno Orb Voice & Hybrid Offline TTS Modal (lazy-loaded on open) -->
{#if voiceOrbOpen}
  {#await import('./components/shared/VoiceOrbModal.svelte') then { default: VoiceOrbModal }}
    <VoiceOrbModal
      open={voiceOrbOpen}
      openSeq={voiceOrbOpenSeq}
      {themeKey}
      {desktopMode}
      initialMode={voiceOrbMode}
      crossAppMode={voiceOrbCrossApp}
      autoStartDictation={voiceOrbAutoStart}
      autoStartTts={voiceOrbAutoStartTts}
      initialText={voiceOrbInitialText}
      {ttsRate}
      getCursorTarget={() => lastEditableTarget}
      getCursorRange={() => lastEditableRange}
      onRateChange={(r) => changeTtsRate(r, true)}
      onNotify={showToast}
      onClose={() => {
        voiceOrbOpen = false;
        voiceOrbAutoStart = false;
        voiceOrbAutoStartTts = false;
        voiceOrbCrossApp = false;
      }}
    />
  {/await}
{/if}

<!-- 8. Theme-Reflective "Are you sure?" Exit Confirmation Modal -->
{#if exitModalOpen}
  <div
    class="exit-backdrop no-print"
    role="presentation"
    onclick={() => !exitBusy && (exitModalOpen = false)}
  >
    <div
      class="exit-modal aerogel-rain"
      role="dialog"
      aria-modal="true"
      aria-labelledby="exitModalTitle"
      tabindex="-1"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.key === 'Escape' && !exitBusy && (exitModalOpen = false)}
    >
      <div class="exit-head hairline-b">
        <span class="brand-badge hairline-all"><JunoLogo size={18} /></span>
        <h2 id="exitModalTitle" class="font-juno-serif">Exit Juno?</h2>
      </div>

      <div class="exit-body">
        {#if exitHasUnsaved || exitHasPlayback}
          <div class="exit-warnings">
            {#if exitHasUnsaved}
              <div class="exit-warn-pill">⚠ You have unsaved edits in your open studio.</div>
            {/if}
            {#if exitHasPlayback}
              <div class="exit-warn-pill">♪ Active audio playback will be stopped cleanly.</div>
            {/if}
          </div>
        {/if}
        <p class="exit-note">
          All active sessions, audio, and unsaved state will be closed cleanly before Juno exits.
        </p>
      </div>

      <div class="exit-actions hairline-t">
        <button
          type="button"
          class="exit-cancel hairline-all"
          disabled={exitBusy}
          onclick={() => (exitModalOpen = false)}
        >
          Cancel
        </button>
        {#if desktopMode && trayActive && closeToTray}
          <button
            type="button"
            class="exit-tray hairline-all"
            disabled={exitBusy}
            onclick={handleMinimizeToTrayFromModal}
          >
            Minimize to Tray
          </button>
        {/if}
        <button
          type="button"
          class="exit-confirm"
          disabled={exitBusy}
          onclick={handleConfirmExit}
        >
          {exitBusy ? 'Exiting…' : exitHasUnsaved ? 'Save & Exit' : 'Exit Juno'}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- 9. Web Mode Clean Stopped Screen -->
{#if webShutdownDone}
  <div class="stopped-overlay" role="status" aria-live="polite">
    <div class="stopped-card aerogel-rain">
      <span class="brand-badge hairline-all"><JunoLogo size={28} /></span>
      <h1 class="font-juno-serif">Juno has stopped</h1>
      <p>All active sessions and local databases have been closed cleanly. You may now close this browser tab.</p>
    </div>
  </div>
{/if}

<style>
  .tb-left,
  .tb-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }
  .tb-center {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 11px;
    color: var(--muted);
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
  }
  .brand-btn {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 0 4px 0 0;
  }
  .brand-badge {
    width: 24px;
    height: 24px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: rgba(var(--bg-rgb), 0.34);
  }
  .brand-name {
    font-size: 12px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
  }
  .mode-tag {
    font-size: 10.5px;
    padding: 2px 9px;
    border-radius: 999px;
    color: var(--accent);
    background: rgba(var(--bg-rgb), 0.24);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .status-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--warn);
    display: inline-block;
  }
  .status-dot.online {
    background: var(--ok);
  }
  .tb-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11px;
    background: rgba(var(--bg-rgb), 0.26);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .swatch-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    border: 1px solid rgba(255, 255, 255, 0.4);
  }
  .swatch-name {
    max-width: 104px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .tb-icon {
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 12px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.26);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .tb-icon.music-playing,
  .tb-icon.orb-active {
    color: var(--accent);
    border-color: var(--pop-orange);
    box-shadow: 0 0 12px rgba(255, 122, 61, 0.38);
  }
  .win-controls {
    display: flex;
    align-items: center;
    gap: 2px;
    padding-left: 8px;
    margin-left: 4px;
    border-left: 1px solid rgba(var(--accent-rgb), 0.16);
  }
  .win-ctrl {
    width: 34px;
    height: 28px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: 7px;
    font-size: 12px;
    color: var(--muted);
    transition: background 0.15s ease, color 0.15s ease;
  }
  .win-ctrl:hover {
    background: rgba(var(--accent-rgb), 0.14);
    color: var(--ink);
  }
  .win-ctrl.close:hover {
    background: rgba(235, 78, 78, 0.85);
    color: #fff;
  }
  .rail-nav {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    width: 100%;
  }
  .rail-btn {
    width: 100%;
    padding: 8px 4px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    font-size: 10px;
    line-height: 1.15;
    text-align: center;
    border: 1px solid transparent;
  }
  .rail-btn:hover {
    background: rgba(var(--accent-rgb), 0.08);
  }
  .rail-ver {
    font-size: 9px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    opacity: 0.58;
    text-align: center;
    color: var(--muted);
  }
  .mob-btn {
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 11px;
    white-space: nowrap;
  }
  .drawer-pos {
    position: fixed;
    top: 52px;
    right: 16px;
    z-index: 60;
  }
  .theme-drawer-pos {
    width: min(92vw, 576px);
  }
  .settings-drawer-pos {
    width: min(92vw, 356px);
  }
  .drawer-card {
    border-radius: 20px;
    padding: 18px;
    max-height: calc(100vh - 96px);
    overflow-y: auto;
  }
  .drawer-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 10px;
    margin-bottom: 12px;
  }
  .drawer-title {
    margin: 0;
    font-size: 12px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--accent);
    font-weight: 400;
  }
  .close-pill {
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .theme-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
    gap: 8px;
  }
  .theme-chip {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 8px 9px;
    border-radius: 12px;
    text-align: left;
    font-size: 11.5px;
    background: rgba(var(--bg-rgb), 0.24);
    transition: transform 0.16s ease, border-color 0.2s ease, background 0.2s ease;
  }
  .theme-chip:hover {
    transform: translateY(-1px);
  }
  .theme-chip.active {
    border-color: var(--pop-orange);
    background: rgba(var(--brand-rgb), 0.25);
  }
  .chip-orb {
    width: 15px;
    height: 15px;
    border-radius: 50%;
    flex-shrink: 0;
    border: 1px solid rgba(255, 255, 255, 0.3);
  }
  .chip-name {
    min-width: 0;
    flex: 1;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .chip-name small {
    opacity: 0.58;
    font-size: 9.5px;
    margin-left: 3px;
  }
  .settings-body {
    display: flex;
    flex-direction: column;
    gap: 12px;
    font-size: 12px;
  }
  .set-field {
    display: flex;
    flex-direction: column;
    gap: 5px;
    color: var(--muted);
  }
  .set-input,
  .set-sel {
    padding: 7px 10px;
    border-radius: 10px;
    color: var(--ink);
    outline: none;
  }
  .set-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    color: var(--muted);
  }
  .cmd-set-card {
    flex: 0 0 auto;
    flex-shrink: 0;
    border-radius: 14px;
    padding: 10px 11px;
    background: rgba(var(--panel-rgb), 0.36);
    border: 0.8px solid rgba(var(--accent-rgb), 0.24);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  :global(html[data-scheme='light']) .cmd-set-card {
    background: rgba(255, 255, 255, 0.62);
    border-color: rgba(var(--accent-rgb), 0.38);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
  }
  .cmd-set-title {
    font-size: 10.5px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .cmd-theme-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 5px;
  }
  .cmd-theme-btn {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 7px;
    border-radius: 9px;
    font-size: 11px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
    border: 0.8px solid rgba(var(--accent-rgb), 0.22);
    text-align: left;
  }
  :global(html[data-scheme='light']) .cmd-theme-btn {
    background: rgba(255, 255, 255, 0.72);
  }
  .cmd-theme-btn.active {
    border-color: var(--brand);
    background: rgba(var(--brand-rgb), 0.26);
    font-weight: 600;
  }
  .cmd-theme-dot {
    width: 11px;
    height: 11px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .cmd-theme-lbl {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .vol-slider {
    width: 112px;
  }
  .music-status {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
    line-height: 1.45;
  }
  .music-btns {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }
  .music-btns button:disabled {
    opacity: 0.4;
    cursor: default;
  }
  .sb-left,
  .sb-right {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .sb-left {
    min-width: 0;
    overflow: hidden;
  }
  .sb-right {
    flex-shrink: 0;
  }
  .sb-item {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .sb-item strong {
    font-weight: 500;
    color: var(--ink);
  }
  .sb-sep {
    opacity: 0.35;
    flex-shrink: 0;
  }
  .sb-badge {
    font-size: 10px;
    padding: 1px 7px;
    border-radius: 6px;
    color: var(--accent);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .toast-wrap {
    position: fixed;
    bottom: 38px;
    right: 18px;
    z-index: 70;
  }
  .toast-card {
    border-radius: 14px;
    padding: 10px 14px;
    font-size: 12px;
    display: flex;
    align-items: center;
    gap: 12px;
    max-width: 380px;
  }
  .undo-btn {
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--pop-orange);
    color: #fff;
    font-weight: 600;
    font-size: 11px;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .rail-footer {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }
  .rail-exit-btn {
    color: var(--danger-soft, #fca5a5);
  }
  .exit-settings-btn {
    padding: 7px 12px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 600;
    color: var(--danger-soft, #fca5a5);
    background: rgba(var(--bg-rgb), 0.28);
    text-align: center;
  }
  .exit-backdrop {
    position: fixed;
    inset: 0;
    z-index: 200;
    background: var(--modal-backdrop, rgba(8, 12, 22, 0.65));
    backdrop-filter: blur(8px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .exit-modal {
    width: min(460px, 94vw);
    border-radius: 22px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.94));
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .exit-head {
    padding: 16px 18px;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .exit-head h2 {
    margin: 0;
    font-size: 16px;
    color: var(--ink);
  }
  .exit-body {
    padding: 14px 18px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .exit-warnings {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .exit-warn-pill {
    padding: 7px 10px;
    border-radius: 10px;
    font-size: 12px;
    color: var(--warn, #ff9f7a);
    background: rgba(var(--bg-rgb), 0.3);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
  }
  .exit-note {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--muted);
  }
  .exit-actions {
    padding: 12px 18px;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 8px;
    flex-wrap: wrap;
  }
  .exit-cancel,
  .exit-tray {
    padding: 7px 14px;
    border-radius: 10px;
    font-size: 12px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.26);
  }
  .exit-confirm {
    padding: 7px 14px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 600;
    background: var(--danger, #dc2626);
    color: #ffffff;
  }
  .stopped-overlay {
    position: fixed;
    inset: 0;
    z-index: 250;
    background: var(--bg);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }
  .stopped-card {
    max-width: 440px;
    border-radius: 24px;
    padding: 28px 26px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }
  .stopped-card h1 {
    margin: 0;
    font-size: 22px;
    color: var(--ink);
  }
  .stopped-card p {
    margin: 0;
    font-size: 13px;
    line-height: 1.55;
    color: var(--muted);
  }
  .voice-compute-row {
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .voice-status-pill {
    font-size: 11px;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: 999px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.25);
    letter-spacing: 0.02em;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .seg-toggle {
    display: inline-flex;
    align-items: center;
    border-radius: 999px;
    padding: 2px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.34);
    background: rgba(var(--bg-rgb), 0.28);
    gap: 2px;
  }
  .seg-btn {
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--muted);
    background: transparent;
    border: none;
    cursor: pointer;
    transition: background-color 0.2s ease, color 0.2s ease;
  }
  .seg-btn.is-on {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .seg-btn:disabled {
    opacity: 0.45;
    cursor: default;
  }
  @media (max-width: 767px) {
    .tb-center,
    .swatch-name {
      display: none;
    }
  }
</style>

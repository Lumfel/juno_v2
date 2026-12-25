<script lang="ts">
  import { onDestroy, onMount, type Snippet } from 'svelte';
  import {
    createReminder,
    createTask,
    deleteReminder,
    deleteTask as deleteTaskApi,
    getOllamaModels,
    getStudyStats,
    listDecks,
    listDocuments,
    listReminders,
    listSongs,
    listTasks,
    updateTask
  } from '../lib/bridge';
  import { engineScheduler } from '../lib/engineScheduler';
  import type { JunoMusicPlayer, MusicSnapshot } from '../lib/musicPlayer';
  import type { PageId } from '../lib/particleEngine';
  import { THEMES, type ThemeKey } from '../lib/themes';
  import type { CommandPanelSettings, CommandPanelTimeFormat } from '../lib/commandPanelSettings';

  interface Props {
    themeKey: ThemeKey;
    assistantName?: string;
    settings: CommandPanelSettings;
    musicSnap?: MusicSnapshot;
    musicPlayer?: JunoMusicPlayer | null;
    voiceOrbOpen?: boolean;
    onToggleMusic?: () => void;
    onSetMusicShuffle?: (on: boolean) => void;
    onSetMusicVolume?: (vol: number) => void;
    onRescanMusic?: () => void;
    onOpenVoiceOrb?: () => void;
    onCycleTheme?: () => void;
    onNotify?: (msg: string) => void;
    onNavigate?: (page: PageId) => void;
    settingsContent?: Snippet;
    onOpenSettings?: () => void;
  }

  let {
    themeKey,
    assistantName = 'JUNO',
    settings,
    musicSnap,
    musicPlayer = null,
    voiceOrbOpen = false,
    onToggleMusic,
    onSetMusicShuffle,
    onSetMusicVolume,
    onRescanMusic,
    onOpenVoiceOrb,
    onCycleTheme,
    onNotify,
    onNavigate,
    settingsContent,
    onOpenSettings
  }: Props = $props();

  type HubTab = 'tasks' | 'calendar' | 'alarms' | 'music';
  type HeroViewState = 'default' | 'calendar' | 'settings' | 'music' | 'resume' | 'alarms';
  type SoundSubTab = 'songs' | 'queue' | 'playlists';

  interface CmdTask {
    id: string;
    dbId?: number;
    text: string;
    done: boolean;
  }

  interface CmdEvent {
    id: string;
    dbId?: number;
    dateKey: string; // YYYY-MM-DD
    time: string; // HH:MM (24h canonical)
    title: string;
  }

  interface RecentResumeItem {
    id: string;
    kind: 'word' | 'slides' | 'song';
    badge: string;
    title: string;
    updatedAt: string;
    page: PageId;
  }

  interface CmdAlarm {
    id: string;
    time: string;
    label: string;
    on: boolean;
  }

  interface PersistedCmdData {
    tasks: CmdTask[];
    events: CmdEvent[];
    alarms: CmdAlarm[];
  }

  const DATA_STORAGE_KEY = 'juno_command_panel_data_v1';
  const WEEKDAYS_SHORT = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'] as const;
  const WEEKDAYS_SINGLE = ['S', 'M', 'T', 'W', 'T', 'F', 'S'] as const;
  const MONTHS_SHORT = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'] as const;
  const MONTHS_FULL = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December'
  ] as const;

  function toDateKey(d: Date): string {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  function formatTimeDisplay(hhmm: string, fmt: CommandPanelTimeFormat): string {
    const m = /^(\d{1,2}):(\d{2})/.exec((hhmm || '').trim());
    if (!m) return hhmm;
    const h24 = Math.max(0, Math.min(23, parseInt(m[1], 10)));
    const mm = m[2];
    if (fmt === '24h') {
      return `${String(h24).padStart(2, '0')}:${mm}`;
    }
    const period = h24 >= 12 ? 'PM' : 'AM';
    const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
    return `${h12}:${mm} ${period}`;
  }

  /** Gentle offline Web Audio chime for Pomodoro completion & Alarms (auto-closes AudioContext). */
  function playSoftChime() {
    if (typeof window === 'undefined') return;
    try {
      const AC =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return;
      const ctx = new AC();
      const notes = [523.25, 659.25, 783.99]; // C5 - E5 - G5 soft triad
      const now = ctx.currentTime + 0.02;
      notes.forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        const t0 = now + i * 0.14;
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, t0);
        gain.gain.setValueAtTime(0.0001, t0);
        gain.gain.linearRampToValueAtTime(0.14, t0 + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0004, t0 + 0.9);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t0);
        osc.stop(t0 + 0.95);
      });
      setTimeout(() => {
        void ctx.close().catch(() => {});
      }, 1500);
    } catch {
      // Ignore Web Audio restrictions
    }
  }

  const nowInit = new Date();
  let todayKey = $state(toDateKey(nowInit));
  let liveNow = $state(nowInit);
  let destroyed = false;
  let prefersReducedMotion = $state(
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false
  );

  function defaultData(): PersistedCmdData {
    const nextDay = new Date(nowInit.getFullYear(), nowInit.getMonth(), nowInit.getDate() + 1);
    const nextDayKey = toDateKey(nextDay);
    return {
      tasks: [
        { id: 't1', text: 'Review morning notes', done: false },
        { id: 't2', text: 'Polish presentation slides', done: true },
        { id: 't3', text: 'Quiet evening reading', done: false }
      ],
      events: [
        { id: 'e1', dateKey: todayKey, time: '10:00', title: 'Focus session' },
        { id: 'e2', dateKey: todayKey, time: '15:30', title: 'Design check-in' },
        { id: 'e3', dateKey: nextDayKey, time: '09:30', title: 'Weekly planning' }
      ],
      alarms: [
        { id: 'a1', time: '07:00', label: 'Morning', on: true },
        { id: 'a2', time: '14:00', label: 'Stretch', on: false },
        { id: 'a3', time: '22:30', label: 'Wind down', on: true }
      ]
    };
  }

  function isValidTask(x: unknown): x is CmdTask {
    if (!x || typeof x !== 'object') return false;
    const r = x as Record<string, unknown>;
    return typeof r.id === 'string' && typeof r.text === 'string' && typeof r.done === 'boolean';
  }

  function isValidEvent(x: unknown): x is CmdEvent {
    if (!x || typeof x !== 'object') return false;
    const r = x as Record<string, unknown>;
    return (
      typeof r.id === 'string' &&
      typeof r.dateKey === 'string' &&
      typeof r.time === 'string' &&
      typeof r.title === 'string'
    );
  }

  function isValidAlarm(x: unknown): x is CmdAlarm {
    if (!x || typeof x !== 'object') return false;
    const r = x as Record<string, unknown>;
    return (
      typeof r.id === 'string' &&
      typeof r.time === 'string' &&
      typeof r.label === 'string' &&
      typeof r.on === 'boolean'
    );
  }

  function loadData(): PersistedCmdData {
    if (typeof window === 'undefined') return defaultData();
    try {
      const raw = window.localStorage.getItem(DATA_STORAGE_KEY);
      if (!raw) return defaultData();
      const parsed = JSON.parse(raw) as Partial<PersistedCmdData>;
      const fb = defaultData();
      return {
        tasks: Array.isArray(parsed.tasks) ? parsed.tasks.filter(isValidTask) : fb.tasks,
        events: Array.isArray(parsed.events) ? parsed.events.filter(isValidEvent) : fb.events,
        alarms: Array.isArray(parsed.alarms) ? parsed.alarms.filter(isValidAlarm) : fb.alarms
      };
    } catch {
      return defaultData();
    }
  }

  const initData = loadData();

  // Interactive hub & hero state ('default' | 'calendar' | 'settings' | 'music')
  let hubTab = $state<HubTab>('tasks');
  let heroView = $state<HeroViewState>('default');
  let paneDirection = $state<'open' | 'close'>('open');
  let paneAnimNonce = $state(0);

  // Sound Manager local UI state
  let soundTab = $state<SoundSubTab>('songs');
  let newPlaylistName = $state('');
  let expandedPlaylistId = $state<string | null>(null);
  let plPickerTrackFile = $state<string | null>(null);
  let lastNonZeroVolume = 0.35;

  const musicPlaying = $derived(Boolean(musicSnap?.playing));
  const activePlaylistObj = $derived.by(() =>
    musicSnap?.activePlaylistId
      ? (musicSnap.playlists.find((p) => p.id === musicSnap.activePlaylistId) ?? null)
      : null
  );
  const repeatLabel = $derived.by(() => {
    const mode = musicSnap?.repeatMode ?? 'all';
    if (mode === 'one') return 'Replay 1';
    if (mode === 'all') return 'Loop All';
    return 'Loop Off';
  });

  function toggleMute() {
    const cur = musicSnap?.volume ?? 0.35;
    if (cur > 0.005) {
      lastNonZeroVolume = cur;
      onSetMusicVolume?.(0);
    } else {
      onSetMusicVolume?.(lastNonZeroVolume > 0.02 ? lastNonZeroVolume : 0.35);
    }
  }

  function handleCreatePlaylist() {
    const name = newPlaylistName.trim();
    if (!name || !musicPlayer) return;
    const created = musicPlayer.createPlaylist(name);
    if (created) {
      newPlaylistName = '';
      expandedPlaylistId = created.id;
      onNotify?.(`Created playlist "${created.name}".`);
    }
  }

  // Power ring & Dual Battery + Pomodoro Liquid Ring state
  let powerMode = $state<'battery' | 'pomodoro'>('battery');
  let powerPct = $state(85);
  let powerCharging = $state(false);
  let cleanupBatteryListeners: (() => void) | null = null;

  let pomoTotalSec = $state(25 * 60);
  let pomoRemainingSec = $state(25 * 60);
  let pomoRunning = $state(false);
  let pomoTimer: ReturnType<typeof setInterval> | null = null;

  // Live idle clock + Local Status (Ollama online + Study due) + Quick Resume items
  let ollamaOnline = $state<boolean | null>(null);
  let studyDueCount = $state(0);
  let recentItems = $state<RecentResumeItem[]>([]);
  let recentLoading = $state(false);

  const liveClockMain = $derived.by(() => {
    const h24 = liveNow.getHours();
    const mm = String(liveNow.getMinutes()).padStart(2, '0');
    if (settings.timeFormat === '24h') {
      return `${String(h24).padStart(2, '0')}:${mm}`;
    }
    const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
    return `${h12}:${mm}`;
  });
  const liveClockPeriod = $derived(settings.timeFormat === '12h' ? (liveNow.getHours() >= 12 ? 'PM' : 'AM') : '');

  const pomoDisplay = $derived.by(() => {
    const m = Math.floor(pomoRemainingSec / 60);
    const s = pomoRemainingSec % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  });

  const activePowerFillPct = $derived(
    powerMode === 'pomodoro'
      ? Math.round((pomoRemainingSec / Math.max(1, pomoTotalSec)) * 100)
      : powerPct
  );

  function stopPomodoroInterval() {
    pomoRunning = false;
    if (pomoTimer) {
      clearInterval(pomoTimer);
      pomoTimer = null;
    }
  }

  function startPomodoro() {
    if (destroyed) return;
    if (pomoRemainingSec <= 0) {
      pomoRemainingSec = pomoTotalSec;
    }
    if (pomoTimer) clearInterval(pomoTimer);
    pomoRunning = true;
    pomoTimer = setInterval(() => {
      if (destroyed || !pomoRunning) {
        stopPomodoroInterval();
        return;
      }
      if (pomoRemainingSec <= 1) {
        pomoRemainingSec = 0;
        stopPomodoroInterval();
        playSoftChime();
        onNotify?.('🍅 Focus timer complete!');
        drawWavesOnce();
        return;
      }
      pomoRemainingSec -= 1;
      drawWavesOnce();
    }, 1000);
  }

  function togglePomodoroRun() {
    if (pomoRunning) stopPomodoroInterval();
    else startPomodoro();
  }

  function resetPomodoro(minutes?: number) {
    stopPomodoroInterval();
    if (minutes !== undefined) {
      pomoTotalSec = Math.max(1, Math.round(minutes)) * 60;
    }
    pomoRemainingSec = pomoTotalSec;
    drawWavesOnce();
  }

  function launchCountdownPreset(minutes: number) {
    powerMode = 'pomodoro';
    resetPomodoro(minutes);
    startPomodoro();
    onNotify?.(`Started ${minutes}-minute focus timer.`);
  }

  async function refreshLocalStatus() {
    try {
      const [oll, st] = await Promise.allSettled([getOllamaModels(), getStudyStats()]);
      if (destroyed) return;
      if (oll.status === 'fulfilled') {
        ollamaOnline = Boolean(oll.value?.online);
      } else {
        ollamaOnline = false;
      }
      if (st.status === 'fulfilled') {
        studyDueCount = Number(st.value?.due_today || 0);
      }
    } catch {
      if (!destroyed) ollamaOnline = false;
    }
  }

  async function refreshQuickResume() {
    recentLoading = true;
    try {
      const [docsRes, decksRes, songsRes] = await Promise.allSettled([
        listDocuments(),
        listDecks(),
        listSongs()
      ]);
      if (destroyed) return;
      const merged: RecentResumeItem[] = [];
      if (docsRes.status === 'fulfilled') {
        for (const d of docsRes.value.documents || []) {
          merged.push({
            id: `doc_${d.id}`,
            kind: 'word',
            badge: 'Word',
            title: d.title || 'Untitled Document',
            updatedAt: d.updated_at || d.created_at || '',
            page: 'word'
          });
        }
      }
      if (decksRes.status === 'fulfilled') {
        for (const dk of decksRes.value.decks || []) {
          merged.push({
            id: `deck_${dk.id}`,
            kind: 'slides',
            badge: 'Slides',
            title: dk.title || 'Untitled Deck',
            updatedAt: dk.updated_at || dk.created_at || '',
            page: 'slides'
          });
        }
      }
      if (songsRes.status === 'fulfilled') {
        for (const s of songsRes.value.songs || []) {
          merged.push({
            id: `song_${s.id}`,
            kind: 'song',
            badge: 'Song',
            title: s.title || 'Untitled Song',
            updatedAt: s.updated_at || s.created_at || '',
            page: 'word'
          });
        }
      }
      merged.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
      recentItems = merged.slice(0, 5);
    } finally {
      if (!destroyed) recentLoading = false;
    }
  }

  function parseDueAt(dueAt: string): { dateKey: string; time: string } {
    const m = /^(\d{4}-\d{2}-\d{2})(?:[T\s](\d{2}:\d{2}))?/.exec((dueAt || '').trim());
    if (m) {
      return { dateKey: m[1], time: m[2] || '09:00' };
    }
    return { dateKey: todayKey, time: '09:00' };
  }

  async function syncWorkspaceFromBackend() {
    try {
      const [tRes, rRes] = await Promise.allSettled([
        listTasks(undefined, true),
        listReminders(undefined, true)
      ]);
      if (destroyed) return;
      if (tRes.status === 'fulfilled' && Array.isArray(tRes.value.tasks)) {
        tasks = tRes.value.tasks.map((t) => ({
          id: `db_t_${t.id}`,
          dbId: t.id,
          text: t.title,
          done: Boolean(t.done)
        }));
      }
      if (rRes.status === 'fulfilled' && Array.isArray(rRes.value.reminders)) {
        events = rRes.value.reminders.map((r) => {
          const parsed = parseDueAt(r.due_at);
          return {
            id: `db_r_${r.id}`,
            dbId: r.id,
            dateKey: parsed.dateKey,
            time: parsed.time,
            title: r.title
          };
        });
      }
      persistData();
    } catch {
      // Keep local fallback cleanly
    }
  }

  // Date & calendar state
  let selectedDate = $state<Date>(new Date(nowInit.getFullYear(), nowInit.getMonth(), nowInit.getDate()));
  let calYear = $state(nowInit.getFullYear());
  let calMonth = $state(nowInit.getMonth());

  // Persisted lists
  let tasks = $state<CmdTask[]>(initData.tasks);
  let events = $state<CmdEvent[]>(initData.events);
  let alarms = $state<CmdAlarm[]>(initData.alarms);

  let newTaskText = $state('');
  let newEventTitle = $state('');
  let newEventTime = $state('');
  let newAlarmTime = $state('08:30');
  let newAlarmLabel = $state('');
  let lastFiredAlarmMin = '';

  // Reaction & theme-flow states
  let recoilActive = $state(false);
  let datePulseActive = $state(false);
  let themeFlowActive = $state(false);
  let recoilTimer: ReturnType<typeof setTimeout> | null = null;
  let datePulseTimer: ReturnType<typeof setTimeout> | null = null;
  let themeFlowTimer: ReturnType<typeof setTimeout> | null = null;
  let clockTickerTimer: ReturnType<typeof setInterval> | null = null;
  let lastThemeKey: ThemeKey | null = null;

  // Wave canvases & non-reactive RAF state
  let slabEl = $state<HTMLElement | null>(null);
  let heroCanvasEl = $state<HTMLCanvasElement | null>(null);
  let powerCanvasEl = $state<HTMLCanvasElement | null>(null);
  let slabResizeObs: ResizeObserver | null = null;
  let waveRafId: number | null = null;
  let wavePaused = false;
  let wavePhase = 0;
  let waveSurge = 0;
  let unregScheduler: (() => void) | null = null;

  const activeTheme = $derived(THEMES[themeKey] ?? THEMES.paul);
  const selectedDateKey = $derived(toDateKey(selectedDate));
  const selectedDayNum = $derived(selectedDate.getDate());
  const selectedWeekday = $derived(WEEKDAYS_SHORT[selectedDate.getDay()]);
  const selectedMonthYear = $derived(`${MONTHS_SHORT[selectedDate.getMonth()]} ${selectedDate.getFullYear()}`);

  const dayEvents = $derived.by(() =>
    events
      .filter((ev) => ev.dateKey === selectedDateKey)
      .sort((a, b) => a.time.localeCompare(b.time))
  );

  const eventDateSet = $derived.by(() => new Set(events.map((ev) => ev.dateKey)));

  interface CalCell {
    date: Date;
    dateKey: string;
    day: number;
    inMonth: boolean;
    isToday: boolean;
    isSelected: boolean;
    hasEvent: boolean;
  }

  const calendarCells = $derived.by<CalCell[]>(() => {
    const first = new Date(calYear, calMonth, 1);
    const startWeekday = first.getDay();
    const daysInMonth = new Date(calYear, calMonth + 1, 0).getDate();
    const prevMonthDays = new Date(calYear, calMonth, 0).getDate();
    const cells: CalCell[] = [];

    for (let i = startWeekday - 1; i >= 0; i -= 1) {
      const d = new Date(calYear, calMonth - 1, prevMonthDays - i);
      const dk = toDateKey(d);
      cells.push({
        date: d,
        dateKey: dk,
        day: d.getDate(),
        inMonth: false,
        isToday: dk === todayKey,
        isSelected: dk === selectedDateKey,
        hasEvent: eventDateSet.has(dk)
      });
    }
    for (let day = 1; day <= daysInMonth; day += 1) {
      const d = new Date(calYear, calMonth, day);
      const dk = toDateKey(d);
      cells.push({
        date: d,
        dateKey: dk,
        day,
        inMonth: true,
        isToday: dk === todayKey,
        isSelected: dk === selectedDateKey,
        hasEvent: eventDateSet.has(dk)
      });
    }
    const rem = 42 - cells.length;
    for (let i = 1; i <= rem; i += 1) {
      const d = new Date(calYear, calMonth + 1, i);
      const dk = toDateKey(d);
      cells.push({
        date: d,
        dateKey: dk,
        day: d.getDate(),
        inMonth: false,
        isToday: dk === todayKey,
        isSelected: dk === selectedDateKey,
        hasEvent: eventDateSet.has(dk)
      });
    }
    return cells;
  });

  function persistData() {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(DATA_STORAGE_KEY, JSON.stringify({ tasks, events, alarms }));
    } catch {
      // Ignore quota errors
    }
  }

  function triggerRecoil() {
    if (destroyed || prefersReducedMotion || !settings.tileReactions) return;
    recoilActive = false;
    if (recoilTimer) {
      clearTimeout(recoilTimer);
      recoilTimer = null;
    }
    queueMicrotask(() => {
      if (destroyed) return;
      recoilActive = true;
      recoilTimer = setTimeout(() => {
        if (destroyed) return;
        recoilActive = false;
        recoilTimer = null;
      }, 480);
    });
  }

  function triggerDatePulse() {
    if (destroyed || prefersReducedMotion || !settings.tileReactions) return;
    datePulseActive = false;
    if (datePulseTimer) {
      clearTimeout(datePulseTimer);
      datePulseTimer = null;
    }
    queueMicrotask(() => {
      if (destroyed) return;
      datePulseActive = true;
      datePulseTimer = setTimeout(() => {
        if (destroyed) return;
        datePulseActive = false;
        datePulseTimer = null;
      }, 420);
    });
  }

  function setHeroView(next: HeroViewState) {
    if (heroView === next) return;
    paneDirection = next === 'default' ? 'close' : 'open';
    heroView = next;
    paneAnimNonce += 1;
    if (next === 'calendar') {
      calYear = selectedDate.getFullYear();
      calMonth = selectedDate.getMonth();
    } else if (next === 'settings') {
      onOpenSettings?.();
    } else if (next === 'resume') {
      void refreshQuickResume();
      void refreshLocalStatus();
    }
    triggerRecoil();
  }

  function handleHubTabClick(next: HubTab) {
    const heroForTab: Record<HubTab, HeroViewState> = {
      tasks: 'resume',
      calendar: 'calendar',
      alarms: 'alarms',
      music: 'music'
    };
    if (hubTab === next) {
      const targetHero = heroForTab[next];
      setHeroView(heroView === targetHero ? 'default' : targetHero);
      return;
    }
    hubTab = next;
    if (heroView !== 'default' && heroView !== 'settings') {
      setHeroView('default');
    }
  }

  function shiftCalendarMonth(delta: number) {
    const d = new Date(calYear, calMonth + delta, 1);
    calYear = d.getFullYear();
    calMonth = d.getMonth();
  }

  function jumpCalendarToday() {
    const t = new Date();
    selectedDate = new Date(t.getFullYear(), t.getMonth(), t.getDate());
    calYear = t.getFullYear();
    calMonth = t.getMonth();
    triggerDatePulse();
  }

  function pickCalendarDay(cell: CalCell) {
    selectedDate = cell.date;
    calYear = cell.date.getFullYear();
    calMonth = cell.date.getMonth();
    hubTab = 'calendar';
    triggerDatePulse();
  }

  async function addTask() {
    const txt = newTaskText.trim();
    if (!txt) return;
    newTaskText = '';
    const tempId = `t_${Date.now()}`;
    tasks = [...tasks, { id: tempId, text: txt, done: false }];
    persistData();
    try {
      const res = await createTask({ title: txt, start_date: todayKey });
      if (destroyed) return;
      tasks = tasks.map((t) =>
        t.id === tempId ? { id: `db_t_${res.task.id}`, dbId: res.task.id, text: res.task.title, done: Boolean(res.task.done) } : t
      );
      persistData();
    } catch {
      onNotify?.('Saved task locally (Workspace sync offline).');
    }
  }

  async function toggleTask(id: string) {
    const target = tasks.find((t) => t.id === id);
    if (!target) return;
    const nextDone = !target.done;
    tasks = tasks.map((t) => (t.id === id ? { ...t, done: nextDone } : t));
    persistData();
    if (target.dbId !== undefined) {
      try {
        await updateTask(target.dbId, { done: nextDone ? 1 : 0 });
      } catch {
        onNotify?.('Could not sync task status to Workspace.');
      }
    }
  }

  async function deleteTask(id: string) {
    const target = tasks.find((t) => t.id === id);
    tasks = tasks.filter((t) => t.id !== id);
    persistData();
    if (target?.dbId !== undefined) {
      try {
        await deleteTaskApi(target.dbId);
      } catch {
        onNotify?.('Could not delete task from Workspace.');
      }
    }
  }

  async function addEvent() {
    const ttl = newEventTitle.trim();
    if (!ttl) return;
    let timeStr = newEventTime.trim();
    if (!timeStr) {
      const now = new Date();
      timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    }
    const tempId = `e_${Date.now()}`;
    const dk = selectedDateKey;
    events = [...events, { id: tempId, dateKey: dk, time: timeStr, title: ttl }];
    newEventTitle = '';
    newEventTime = '';
    persistData();
    try {
      const res = await createReminder({ title: ttl, due_at: `${dk}T${timeStr}` });
      if (destroyed) return;
      events = events.map((ev) =>
        ev.id === tempId
          ? { id: `db_r_${res.reminder.id}`, dbId: res.reminder.id, dateKey: dk, time: timeStr, title: res.reminder.title }
          : ev
      );
      persistData();
    } catch {
      onNotify?.('Saved event locally (Workspace sync offline).');
    }
  }

  async function deleteEvent(id: string) {
    const target = events.find((ev) => ev.id === id);
    events = events.filter((ev) => ev.id !== id);
    persistData();
    if (target?.dbId !== undefined) {
      try {
        await deleteReminder(target.dbId);
      } catch {
        onNotify?.('Could not delete event from Workspace.');
      }
    }
  }

  function toggleAlarm(id: string) {
    alarms = alarms.map((a) => (a.id === id ? { ...a, on: !a.on } : a));
    persistData();
  }

  function deleteAlarm(id: string) {
    alarms = alarms.filter((a) => a.id !== id);
    persistData();
  }

  function addAlarm() {
    const t = (newAlarmTime || '08:00').trim();
    const lbl = newAlarmLabel.trim() || 'Reminder';
    alarms = [...alarms, { id: `a_${Date.now()}`, time: t, label: lbl, on: true }];
    newAlarmLabel = '';
    persistData();
  }

  function checkClockAndAlarms() {
    if (destroyed) return;
    const now = new Date();
    liveNow = now;
    const curDay = toDateKey(now);
    if (curDay !== todayKey) {
      todayKey = curDay;
    }
    const hhmm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    const stamp = `${curDay} ${hhmm}`;
    if (stamp === lastFiredAlarmMin) return;
    const due = alarms.filter((a) => a.on && a.time === hhmm);
    if (due.length > 0) {
      lastFiredAlarmMin = stamp;
      playSoftChime();
      for (const a of due) {
        onNotify?.(`⏰ Alarm (${formatTimeDisplay(a.time, settings.timeFormat)}): ${a.label}`);
      }
    }
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape' && heroView !== 'default') {
      setHeroView('default');
    }
  }

  function handleTilePointerMove(e: PointerEvent) {
    if (!settings.tileReactions) return;
    const el = e.currentTarget as HTMLElement;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    const mx = ((e.clientX - r.left) / r.width) * 100;
    const my = ((e.clientY - r.top) / r.height) * 100;
    el.style.setProperty('--mx', `${mx.toFixed(1)}%`);
    el.style.setProperty('--my', `${my.toFixed(1)}%`);
  }

  function handleSettingsCardPointerMove(e: PointerEvent) {
    if (!settings.tileReactions) return;
    const card = (e.target as HTMLElement | null)?.closest('.cmd-set-card') as HTMLElement | null;
    if (!card) return;
    const r = card.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    card.style.setProperty('--mx', `${(((e.clientX - r.left) / r.width) * 100).toFixed(1)}%`);
    card.style.setProperty('--my', `${(((e.clientY - r.top) / r.height) * 100).toFixed(1)}%`);
  }

  // Trigger Liquid Theme Flow on theme switch
  $effect(() => {
    const tk = themeKey;
    if (lastThemeKey === null) {
      lastThemeKey = tk;
      return;
    }
    if (lastThemeKey !== tk) {
      lastThemeKey = tk;
      if (settings.liquidThemeFlow && !prefersReducedMotion) {
        themeFlowActive = false;
        waveSurge = 1.0;
        if (themeFlowTimer) {
          clearTimeout(themeFlowTimer);
          themeFlowTimer = null;
        }
        queueMicrotask(() => {
          if (destroyed) return;
          themeFlowActive = true;
          drawWavesOnce();
          themeFlowTimer = setTimeout(() => {
            if (destroyed) return;
            themeFlowActive = false;
            themeFlowTimer = null;
          }, 920);
        });
      } else {
        drawWavesOnce();
      }
    }
  });

  // --- Liquid Wave Canvas Renderer (strictly outside Svelte $state) ---
  function drawWaveOnCanvas(
    canvas: HTMLCanvasElement | null,
    phase: number,
    surge: number,
    isPowerTile: boolean
  ) {
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(60, Math.round(rect.width * dpr));
    const h = Math.max(40, Math.round(rect.height * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, w, h);

    const th = THEMES[themeKey] ?? THEMES.paul;
    const isLight = th.scheme === 'light';
    const isReactivePower = isPowerTile && settings.batteryWaveMode !== 'static';
    const clampedFill = Math.max(4, Math.min(98, activePowerFillPct));
    const batteryWaterline = 1 - clampedFill / 100;
    const isActiveEnergy = powerMode === 'pomodoro' ? pomoRunning : powerCharging;
    const layers = isPowerTile
      ? isReactivePower
        ? [
            {
              col: powerMode === 'pomodoro' ? th.brand : th.b2,
              alpha: isLight ? 0.3 : 0.4,
              amp: 0.042,
              freq: 1.85,
              baseY: batteryWaterline,
              speed: isActiveEnergy ? 1.35 : 1.0
            },
            {
              col: th.accent,
              alpha: isLight ? 0.22 : 0.28,
              amp: 0.032,
              freq: 2.35,
              baseY: Math.min(0.98, batteryWaterline + 0.045),
              speed: isActiveEnergy ? -0.95 : -0.7
            }
          ]
        : [
            { col: th.b2, alpha: isLight ? 0.24 : 0.34, amp: 0.065, freq: 1.8, baseY: 0.56, speed: 1.0 },
            { col: th.accent, alpha: isLight ? 0.18 : 0.22, amp: 0.048, freq: 2.3, baseY: 0.66, speed: -0.7 }
          ]
      : [
          { col: th.b1, alpha: isLight ? 0.22 : 0.36, amp: 0.055, freq: 1.35, baseY: 0.58, speed: 0.65 },
          { col: th.b2, alpha: isLight ? 0.2 : 0.32, amp: 0.046, freq: 1.9, baseY: 0.68, speed: -0.5 },
          { col: th.accent, alpha: isLight ? 0.16 : 0.2, amp: 0.036, freq: 2.4, baseY: 0.78, speed: 0.85 }
        ];

    const surgeMult = 1 + surge * 0.9;
    const surgeLift = surge * h * 0.06;

    for (let li = 0; li < layers.length; li += 1) {
      const l = layers[li];
      ctx.beginPath();
      const base = h * l.baseY - surgeLift;
      const amp = h * l.amp * surgeMult;
      ctx.moveTo(0, h);
      const step = Math.max(4, Math.round(w / 48));
      const crestPts: Array<[number, number]> = [];
      for (let x = 0; x <= w + step; x += step) {
        const nx = x / w;
        const y =
          base +
          Math.sin(nx * Math.PI * 2 * l.freq + phase * l.speed + li * 1.4) * amp +
          Math.cos(nx * Math.PI * 1.3 - phase * 0.45 * l.speed) * (amp * 0.4);
        ctx.lineTo(x, y);
        if (isReactivePower && li === 0) crestPts.push([x, y]);
      }
      ctx.lineTo(w, h);
      ctx.closePath();
      ctx.globalAlpha = l.alpha;
      ctx.fillStyle = l.col;
      ctx.fill();

      // Luminous top meniscus foam along the battery waterline (+ charging shimmer) in Reactive mode
      if (isReactivePower && li === 0 && crestPts.length > 1) {
        ctx.beginPath();
        ctx.moveTo(crestPts[0][0], crestPts[0][1]);
        for (let pi = 1; pi < crestPts.length; pi += 1) {
          ctx.lineTo(crestPts[pi][0], crestPts[pi][1]);
        }
        ctx.lineWidth = Math.max(1.2, 1.5 * dpr);
        ctx.strokeStyle = isLight ? 'rgba(255, 255, 255, 0.88)' : 'rgba(255, 255, 255, 0.52)';
        ctx.globalAlpha = powerCharging ? 0.72 + Math.sin(phase * 2.2) * 0.22 : 0.65;
        ctx.stroke();

        if (powerCharging) {
          const glowGrad = ctx.createLinearGradient(0, Math.max(0, base - h * 0.14), 0, Math.min(h, base + h * 0.14));
          glowGrad.addColorStop(0, 'rgba(255, 255, 255, 0)');
          glowGrad.addColorStop(0.5, th.brand);
          glowGrad.addColorStop(1, 'rgba(255, 255, 255, 0)');
          ctx.globalAlpha = 0.22 + Math.sin(phase * 2.4) * 0.1;
          ctx.fillStyle = glowGrad;
          ctx.fillRect(0, Math.max(0, base - h * 0.14), w, h * 0.28);
        }
      }
    }
    ctx.globalAlpha = 1;
  }

  function drawWavesOnce() {
    if (settings.panelStyle !== 'liquid_waves') return;
    drawWaveOnCanvas(heroCanvasEl, wavePhase, waveSurge, false);
    drawWaveOnCanvas(powerCanvasEl, wavePhase * 1.15 + 1.2, waveSurge, true);
  }

  const WAVE_FRAME_INTERVAL_MS = 33; // ~30 FPS cap
  let lastWaveDrawTime = 0;
  let windowBlurred =
    typeof document !== 'undefined' && typeof document.hasFocus === 'function' ? !document.hasFocus() : false;

  function stopWaveLoop() {
    if (waveRafId !== null) {
      cancelAnimationFrame(waveRafId);
      waveRafId = null;
    }
  }

  function tickWaves(now: number) {
    waveRafId = null;
    if (destroyed || wavePaused || document.hidden || windowBlurred || settings.panelStyle !== 'liquid_waves') return;
    const shouldAnimate = !prefersReducedMotion && (settings.liveWaves || waveSurge > 0.01);
    if (!shouldAnimate) {
      drawWavesOnce();
      return;
    }
    if (lastWaveDrawTime > 0 && now - lastWaveDrawTime < WAVE_FRAME_INTERVAL_MS) {
      waveRafId = requestAnimationFrame(tickWaves);
      return;
    }
    lastWaveDrawTime = now;
    wavePhase += 0.032 + waveSurge * 0.06;
    if (waveSurge > 0) {
      waveSurge = Math.max(0, waveSurge - 0.036);
    }
    drawWavesOnce();
    waveRafId = requestAnimationFrame(tickWaves);
  }

  function syncWaveLoop() {
    stopWaveLoop();
    if (destroyed || wavePaused || document.hidden || windowBlurred || settings.panelStyle !== 'liquid_waves') return;
    drawWavesOnce();
    if (!prefersReducedMotion && (settings.liveWaves || waveSurge > 0.01)) {
      lastWaveDrawTime = 0;
      waveRafId = requestAnimationFrame(tickWaves);
    }
  }

  $effect(() => {
    void settings.panelStyle;
    void settings.batteryWaveMode;
    void settings.liveWaves;
    void themeKey;
    void heroCanvasEl;
    void powerCanvasEl;
    void prefersReducedMotion;
    void powerPct;
    void powerCharging;
    void powerMode;
    void pomoRemainingSec;
    void pomoRunning;
    queueMicrotask(() => {
      if (!destroyed) syncWaveLoop();
    });
  });

  onMount(() => {
    const mq = typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)')
      : null;
    const onMqChange = (ev: MediaQueryListEvent) => {
      prefersReducedMotion = ev.matches;
      syncWaveLoop();
    };
    mq?.addEventListener?.('change', onMqChange);

    const onVisChange = () => {
      if (document.hidden) {
        stopWaveLoop();
      } else {
        checkClockAndAlarms();
        void refreshLocalStatus();
        void syncWorkspaceFromBackend();
        syncWaveLoop();
      }
    };
    const onWindowBlur = () => {
      windowBlurred = true;
      stopWaveLoop();
    };
    const onWindowFocus = () => {
      windowBlurred = false;
      syncWaveLoop();
    };
    document.addEventListener('visibilitychange', onVisChange);
    window.addEventListener('blur', onWindowBlur);
    window.addEventListener('focus', onWindowFocus);
    clockTickerTimer = setInterval(checkClockAndAlarms, 1000);
    void refreshLocalStatus();
    void syncWorkspaceFromBackend();

    if (typeof ResizeObserver !== 'undefined' && slabEl) {
      slabResizeObs = new ResizeObserver(() => {
        if (!destroyed) drawWavesOnce();
      });
      slabResizeObs.observe(slabEl);
    }

    unregScheduler = engineScheduler.registerEngine({
      id: 'home-command-panel',
      activePages: ['landing'],
      pause: () => {
        wavePaused = true;
        stopWaveLoop();
      },
      resume: () => {
        wavePaused = false;
        syncWaveLoop();
      },
      dispose: () => {
        wavePaused = true;
        stopWaveLoop();
      }
    });

    // Optional offline Web Battery API readout + live levelchange/chargingchange listeners (fallback: 85%)
    interface BatteryManagerLike extends EventTarget {
      level: number;
      charging: boolean;
    }
    const nav = navigator as Navigator & {
      getBattery?: () => Promise<BatteryManagerLike>;
    };
    if (typeof nav.getBattery === 'function') {
      void nav
        .getBattery()
        .then((bat) => {
          if (destroyed || !bat) return;
          const syncBattery = () => {
            if (destroyed) return;
            if (typeof bat.level === 'number' && Number.isFinite(bat.level)) {
              powerPct = Math.max(1, Math.min(100, Math.round(bat.level * 100)));
            }
            powerCharging = Boolean(bat.charging);
            drawWavesOnce();
          };
          syncBattery();
          bat.addEventListener('levelchange', syncBattery);
          bat.addEventListener('chargingchange', syncBattery);
          cleanupBatteryListeners = () => {
            bat.removeEventListener('levelchange', syncBattery);
            bat.removeEventListener('chargingchange', syncBattery);
          };
        })
        .catch(() => {});
    }

    syncWaveLoop();

    return () => {
      mq?.removeEventListener?.('change', onMqChange);
      document.removeEventListener('visibilitychange', onVisChange);
      window.removeEventListener('blur', onWindowBlur);
      window.removeEventListener('focus', onWindowFocus);
    };
  });

  onDestroy(() => {
    destroyed = true;
    stopWaveLoop();
    stopPomodoroInterval();
    cleanupBatteryListeners?.();
    cleanupBatteryListeners = null;
    slabResizeObs?.disconnect();
    slabResizeObs = null;
    unregScheduler?.();
    if (recoilTimer) {
      clearTimeout(recoilTimer);
      recoilTimer = null;
    }
    if (datePulseTimer) {
      clearTimeout(datePulseTimer);
      datePulseTimer = null;
    }
    if (themeFlowTimer) {
      clearTimeout(themeFlowTimer);
      themeFlowTimer = null;
    }
    if (clockTickerTimer) {
      clearInterval(clockTickerTimer);
      clockTickerTimer = null;
    }
  });

  const powerCircumference = 2 * Math.PI * 22;
  const powerDashOffset = $derived(powerCircumference * (1 - activePowerFillPct / 100));
</script>

<svelte:window onkeydown={handleWindowKeydown} />

<aside
  bind:this={slabEl}
  class="cmd-slab"
  class:is-empty-glass={settings.panelStyle === 'empty_glass'}
  class:is-recoil={recoilActive && settings.tileReactions && !prefersReducedMotion}
  class:is-theme-flow={themeFlowActive && settings.liquidThemeFlow && !prefersReducedMotion}
  class:no-reactions={!settings.tileReactions || prefersReducedMotion}
  style="--cmd-gap: {settings.tileGap}px;"
  aria-label="Juno Command Panel"
>
  <!-- Top Major Tile (1.618fr): Hero Tile ↔ Monthly Calendar -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <section
    class="cmd-tile cmd-hero"
    style="--stagger-i: 0;"
    onpointermove={handleTilePointerMove}
  >
    {#if settings.panelStyle === 'liquid_waves'}
      <canvas bind:this={heroCanvasEl} class="wave-canvas" aria-hidden="true"></canvas>
    {/if}

    {#if themeFlowActive && settings.liquidThemeFlow}
      <div class="liquid-wash" aria-hidden="true"></div>
    {/if}

    {#if settings.paneTransitions && settings.transitionStyle === 'panes' && paneAnimNonce > 0}
      {#key paneAnimNonce}
        <div class="glass-sweep dir-{paneDirection}" aria-hidden="true"></div>
      {/key}
    {/if}

    <div
      class="hero-pane-stage view-{heroView}"
      class:tr-panes={settings.paneTransitions && !prefersReducedMotion && settings.transitionStyle === 'panes'}
      class:tr-ease={settings.paneTransitions && !prefersReducedMotion && settings.transitionStyle === 'ease'}
      class:tr-none={!settings.paneTransitions || prefersReducedMotion}
    >
      <!-- Pane A: Hero View -->
      <div class="hero-pane pane-main" aria-hidden={heroView !== 'default'} inert={heroView !== 'default'}>
        <div class="hero-top-row">
          <div class="hero-brand">
            <span class="hero-brand-name font-juno-serif">{assistantName}</span>
            <span class="hero-theme-name">{activeTheme.name}</span>
          </div>

          <!-- Top-right translucent hairline glass pill: Real Juno Controls (Music, Voice Orb, Theme, Settings) -->
          <div class="status-pill" role="group" aria-label="Quick Juno controls">
            <button
              type="button"
              class="sp-toggle"
              class:is-on={musicPlaying}
              onclick={() => onToggleMusic?.()}
              title={musicPlaying ? 'Pause background music' : 'Play background music'}
              aria-label="Toggle background music"
              aria-pressed={musicPlaying}
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <path d="M8 14.5V5.5l8-1.5v9" />
                <circle cx="6" cy="14.5" r="2" />
                <circle cx="14" cy="13" r="2" />
              </svg>
            </button>
            <button
              type="button"
              class="sp-toggle"
              class:is-on={voiceOrbOpen}
              onclick={() => onOpenVoiceOrb?.()}
              title="Open Juno Voice Orb (Ctrl+Shift+M)"
              aria-label="Open Juno Voice Orb"
              aria-pressed={voiceOrbOpen}
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <rect x="7.5" y="3.2" width="5" height="8.6" rx="2.5" />
                <path d="M4.8 9.8a5.2 5.2 0 0 0 10.4 0M10 15v2.2M7.5 17.2h5" />
              </svg>
            </button>
            <button
              type="button"
              class="sp-toggle"
              onclick={() => onCycleTheme?.()}
              title="Switch Juno theme ({activeTheme.name})"
              aria-label="Switch to next Juno theme"
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="10" cy="10" r="6.4" />
                <path d="M10 3.6a6.4 6.4 0 0 1 0 12.8z" fill="currentColor" opacity="0.35" stroke="none" />
              </svg>
            </button>
            <button
              type="button"
              class="sp-toggle"
              class:is-on={heroView === 'settings'}
              onclick={() => setHeroView(heroView === 'settings' ? 'default' : 'settings')}
              title={heroView === 'settings' ? 'Close Settings' : 'Open Settings'}
              aria-label="Toggle Settings"
              aria-pressed={heroView === 'settings'}
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="10" cy="10" r="2.6" />
                <path d="M10 2.8v1.6M10 15.6v1.6M2.8 10h1.6M15.6 10h1.6M4.9 4.9l1.1 1.1M14 14l1.1 1.1M15.1 4.9L14 6M6 14l-1.1 1.1" />
              </svg>
            </button>
          </div>
        </div>

        <div class="hero-bottom-row">
          <div class="hero-status-col">
            <div class="hero-hint-chip" title={ollamaOnline ? 'Local Ollama is online' : 'Local Ollama is offline'}>
              <span class="dot-live" class:is-online={ollamaOnline === true} class:is-offline={ollamaOnline === false}></span>
              <span>{ollamaOnline === true ? 'Ollama · Online' : ollamaOnline === false ? 'Offline · Local' : 'Local · Quiet'}</span>
            </div>
            {#if studyDueCount > 0}
              <button
                type="button"
                class="study-due-pill"
                onclick={() => onNavigate?.('study')}
                title="Open Juno Study to review due flashcards"
              >
                {studyDueCount} Study due →
              </button>
            {/if}
          </div>

          <!-- Bottom-right Medium-Size Live Digital Clock (respects 12h / 24h setting) -->
          <div class="clock-card" aria-label="Current local time">
            <div class="clock-time-row">
              <strong class="clock-digits">{liveClockMain}</strong>
              {#if liveClockPeriod}
                <span class="clock-period">{liveClockPeriod}</span>
              {/if}
            </div>
            <span class="clock-date-sub">{selectedWeekday} · {MONTHS_SHORT[liveNow.getMonth()]} {liveNow.getDate()}</span>
          </div>
        </div>
      </div>

      <!-- Pane B: Interactive 7-Column Monthly Calendar -->
      <div class="hero-pane pane-calendar" aria-hidden={heroView !== 'calendar'} inert={heroView !== 'calendar'}>
        <div class="cal-head">
          <strong class="cal-month-lbl font-juno-serif">{MONTHS_FULL[calMonth]} {calYear}</strong>
          <div class="cal-nav">
            <button type="button" class="cal-btn" onclick={() => shiftCalendarMonth(-1)} title="Previous month" aria-label="Previous month">‹</button>
            <button type="button" class="cal-btn cal-today" onclick={jumpCalendarToday} title="Jump to Today">Today</button>
            <button type="button" class="cal-btn" onclick={() => shiftCalendarMonth(1)} title="Next month" aria-label="Next month">›</button>
            <button type="button" class="cal-btn cal-close" onclick={() => setHeroView('default')} title="Back to Hero" aria-label="Close calendar">×</button>
          </div>
        </div>

        <div class="cal-weekdays">
          {#each WEEKDAYS_SINGLE as wd, i (i)}
            <span>{wd}</span>
          {/each}
        </div>

        <div class="cal-grid">
          {#each calendarCells as cell (cell.dateKey)}
            <button
              type="button"
              class="cal-cell"
              class:is-out={!cell.inMonth}
              class:is-today={cell.isToday}
              class:is-selected={cell.isSelected}
              onclick={() => pickCalendarDay(cell)}
            >
              <span>{cell.day}</span>
              {#if cell.hasEvent}
                <span class="cal-dot" aria-hidden="true"></span>
              {/if}
            </button>
          {/each}
        </div>
      </div>

      <!-- Pane C: Liquid Glass Settings Menu -->
      <div class="hero-pane pane-settings" aria-hidden={heroView !== 'settings'} inert={heroView !== 'settings'}>
        <div class="set-pane-head">
          <strong class="set-pane-title font-juno-serif">Settings</strong>
          <div class="status-pill set-pill-mini" role="group" aria-label="Settings controls">
            <button
              type="button"
              class="sp-toggle is-on"
              onclick={() => setHeroView('default')}
              title="Close Settings"
              aria-label="Toggle Settings off"
              aria-pressed={true}
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="10" cy="10" r="2.6" />
                <path d="M10 2.8v1.6M10 15.6v1.6M2.8 10h1.6M15.6 10h1.6M4.9 4.9l1.1 1.1M14 14l1.1 1.1M15.1 4.9L14 6M6 14l-1.1 1.1" />
              </svg>
            </button>
            <button
              type="button"
              class="sp-toggle"
              onclick={() => setHeroView('default')}
              title="Back to Hero"
              aria-label="Close Settings"
            >
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round">
                <path d="M5.5 5.5l9 9M14.5 5.5l-9 9" />
              </svg>
            </button>
          </div>
        </div>

        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="set-pane-scroll" onpointermove={handleSettingsCardPointerMove}>
          {#if settingsContent}
            {@render settingsContent()}
          {/if}
        </div>
      </div>

      <!-- Pane D: Integrated Hero Sound Manager -->
      <div class="hero-pane pane-music" aria-hidden={heroView !== 'music'} inert={heroView !== 'music'}>
        <div class="sm-head">
          <div class="sm-title-wrap">
            <strong class="set-pane-title font-juno-serif">Sound Manager</strong>
            {#if activePlaylistObj}
              <span class="sm-pl-badge" title="Active playlist">{activePlaylistObj.name}</span>
            {/if}
          </div>
          <button
            type="button"
            class="cal-btn cal-close"
            onclick={() => setHeroView('default')}
            title="Close Sound Manager"
            aria-label="Close Sound Manager"
          >×</button>
        </div>

        <!-- Sub-Settings Control Bar -->
        <div class="sm-card sm-controls">
          <div class="sm-ctrl-row">
            <button
              type="button"
              class="sm-pill"
              class:is-on={Boolean(musicSnap?.shuffle)}
              onclick={() => onSetMusicShuffle?.(!musicSnap?.shuffle)}
              title="Toggle shuffle"
            >
              Shuffle
            </button>
            <button
              type="button"
              class="sm-pill"
              class:is-on={(musicSnap?.repeatMode ?? 'all') !== 'off'}
              onclick={() => musicPlayer?.cycleRepeatMode()}
              title="Cycle Loop / Replay mode (Off → Loop All → Replay One)"
            >
              {repeatLabel}
            </button>
            <button
              type="button"
              class="sm-pill"
              onclick={() => onRescanMusic?.()}
              title="Rescan local music/ folder"
            >
              Rescan
            </button>
          </div>

          <div class="sm-vol-row">
            <button
              type="button"
              class="sm-mute-btn"
              onclick={toggleMute}
              title={(musicSnap?.volume ?? 0.35) <= 0.005 ? 'Unmute' : 'Mute'}
              aria-label="Toggle mute"
            >
              {(musicSnap?.volume ?? 0.35) <= 0.005 ? '🔇' : '🔊'}
            </button>
            <input
              type="range"
              min="0"
              max="1"
              step="0.01"
              value={musicSnap?.volume ?? 0.35}
              oninput={(e) => onSetMusicVolume?.(Number((e.currentTarget as HTMLInputElement).value))}
              class="sm-vol-slider"
              aria-label="Music volume"
            />
            <span class="sm-vol-pct">{Math.round((musicSnap?.volume ?? 0.35) * 100)}%</span>
          </div>
        </div>

        <!-- Sub-Tabs: Songs | Queue | Playlists -->
        <div class="sm-subtabs" role="tablist" aria-label="Sound Manager views">
          <button
            type="button"
            role="tab"
            aria-selected={soundTab === 'songs'}
            class="sm-subtab"
            class:is-active={soundTab === 'songs'}
            onclick={() => {
              soundTab = 'songs';
              plPickerTrackFile = null;
            }}
          >
            Songs ({musicSnap?.tracks.length ?? 0})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={soundTab === 'queue'}
            class="sm-subtab"
            class:is-active={soundTab === 'queue'}
            onclick={() => (soundTab = 'queue')}
          >
            Queue ({musicSnap?.upNext.length ?? 0})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={soundTab === 'playlists'}
            class="sm-subtab"
            class:is-active={soundTab === 'playlists'}
            onclick={() => (soundTab = 'playlists')}
          >
            Playlists ({musicSnap?.playlists.length ?? 0})
          </button>
        </div>

        <!-- Scrollable Sound Manager Body -->
        <div class="sm-card sm-body">
          {#if soundTab === 'songs'}
            {#if !musicSnap || musicSnap.tracks.length === 0}
              <p class="sm-empty">No songs in local <code>music/</code>. Add audio files and press Rescan.</p>
            {:else}
              <div class="sm-list">
                {#each musicSnap.tracks as tr (tr.file)}
                  {@const isCur = musicSnap.currentTrack?.file === tr.file}
                  <div class="sm-track-wrap">
                    <div class="sm-row" class:is-current={isCur}>
                      <button
                        type="button"
                        class="sm-track-play"
                        onclick={() => musicPlayer?.playTrack(tr.file)}
                        title="Play {tr.name}"
                      >
                        <span class="sm-play-dot">{isCur && musicPlaying ? '▶' : '♪'}</span>
                        <span class="sm-track-name">{tr.name}</span>
                      </button>
                      <div class="sm-row-acts">
                        <button
                          type="button"
                          class="sm-act"
                          onclick={() => {
                            musicPlayer?.enqueueTrack(tr.file);
                            onNotify?.(`Queued "${tr.name}".`);
                          }}
                          title="Add to Up Next queue"
                        >+Q</button>
                        <button
                          type="button"
                          class="sm-act"
                          class:is-on={plPickerTrackFile === tr.file}
                          onclick={() => (plPickerTrackFile = plPickerTrackFile === tr.file ? null : tr.file)}
                          title="Add to a playlist"
                        >+PL</button>
                      </div>
                    </div>
                    {#if plPickerTrackFile === tr.file}
                      <div class="sm-pl-pick">
                        {#if musicSnap.playlists.length === 0}
                          <span class="sm-empty-inline">Create a playlist in Playlists tab first.</span>
                        {:else}
                          {#each musicSnap.playlists as pl (pl.id)}
                            <button
                              type="button"
                              class="sm-pill"
                              onclick={() => {
                                musicPlayer?.addTrackToPlaylist(pl.id, tr.file);
                                plPickerTrackFile = null;
                                onNotify?.(`Added "${tr.name}" to "${pl.name}".`);
                              }}
                            >
                              + {pl.name}
                            </button>
                          {/each}
                        {/if}
                      </div>
                    {/if}
                  </div>
                {/each}
              </div>
            {/if}

          {:else if soundTab === 'queue'}
            <div class="sm-q-head">
              <span class="sm-q-lbl">Up Next ({musicSnap?.upNext.length ?? 0})</span>
              {#if (musicSnap?.upNext.length ?? 0) > 0}
                <button type="button" class="sm-act" onclick={() => musicPlayer?.clearQueue()}>Clear</button>
              {/if}
            </div>
            {#if !musicSnap || musicSnap.upNext.length === 0}
              <p class="sm-empty">Queue is empty. Press <strong>+Q</strong> on any song to queue it next.</p>
            {:else}
              <div class="sm-list">
                {#each musicSnap.upNext as tr, idx (`${tr.file}_${idx}`)}
                  <div class="sm-row">
                    <span class="sm-q-idx">{idx + 1}.</span>
                    <span class="sm-track-name">{tr.name}</span>
                    <div class="sm-row-acts">
                      <button
                        type="button"
                        class="sm-act"
                        disabled={idx === 0}
                        onclick={() => musicPlayer?.moveQueueItem(idx, -1)}
                        aria-label="Move up"
                      >↑</button>
                      <button
                        type="button"
                        class="sm-act"
                        disabled={idx === musicSnap.upNext.length - 1}
                        onclick={() => musicPlayer?.moveQueueItem(idx, 1)}
                        aria-label="Move down"
                      >↓</button>
                      <button
                        type="button"
                        class="sm-act sm-del"
                        onclick={() => musicPlayer?.removeFromQueue(idx)}
                        aria-label="Remove from queue"
                      >×</button>
                    </div>
                  </div>
                {/each}
              </div>
            {/if}

          {:else}
            <form
              class="sm-pl-form"
              onsubmit={(e) => {
                e.preventDefault();
                handleCreatePlaylist();
              }}
            >
              <input
                type="text"
                class="hub-inp"
                bind:value={newPlaylistName}
                placeholder="New playlist…"
                aria-label="New playlist name"
              />
              <button type="submit" class="sm-pill is-on">Create</button>
            </form>

            <div class="sm-list">
              <div class="sm-row" class:is-current={!musicSnap?.activePlaylistId}>
                <button
                  type="button"
                  class="sm-track-play"
                  onclick={() => musicPlayer?.selectPlaylist(null)}
                >
                  <span class="sm-play-dot">♫</span>
                  <span class="sm-track-name">All Songs ({musicSnap?.tracks.length ?? 0})</span>
                </button>
              </div>

              {#each musicSnap?.playlists ?? [] as pl (pl.id)}
                {@const isPlActive = musicSnap?.activePlaylistId === pl.id}
                {@const isPlOpen = expandedPlaylistId === pl.id}
                <div class="sm-track-wrap">
                  <div class="sm-row" class:is-current={isPlActive}>
                    <button
                      type="button"
                      class="sm-track-play"
                      onclick={() => {
                        musicPlayer?.selectPlaylist(pl.id);
                        if (pl.tracks.length > 0) musicPlayer?.playTrack(pl.tracks[0]);
                      }}
                      title="Filter & play {pl.name}"
                    >
                      <span class="sm-play-dot">{isPlActive ? '▶' : '▤'}</span>
                      <span class="sm-track-name">{pl.name} ({pl.tracks.length})</span>
                    </button>
                    <div class="sm-row-acts">
                      <button
                        type="button"
                        class="sm-act"
                        onclick={() => (expandedPlaylistId = isPlOpen ? null : pl.id)}
                        title={isPlOpen ? 'Collapse songs' : 'Inspect & remove songs'}
                      >{isPlOpen ? '▾' : '▸'}</button>
                      <button
                        type="button"
                        class="sm-act sm-del"
                        onclick={() => musicPlayer?.deletePlaylist(pl.id)}
                        title="Delete playlist"
                        aria-label="Delete playlist {pl.name}"
                      >×</button>
                    </div>
                  </div>
                  {#if isPlOpen}
                    <div class="sm-pl-songs">
                      {#if pl.tracks.length === 0}
                        <span class="sm-empty-inline">No tracks yet. Use +PL in Songs tab.</span>
                      {:else}
                        {#each pl.tracks as fn (fn)}
                          {@const trObj = musicSnap?.tracks.find((t) => t.file === fn)}
                          <div class="sm-pl-song-row">
                            <button
                              type="button"
                              class="sm-pl-song-btn"
                              onclick={() => musicPlayer?.playTrack(fn)}
                            >
                              {trObj?.name ?? fn}
                            </button>
                            <button
                              type="button"
                              class="sm-act sm-del"
                              onclick={() => musicPlayer?.removeTrackFromPlaylist(pl.id, fn)}
                              aria-label="Remove track from playlist"
                            >×</button>
                          </div>
                        {/each}
                      {/if}
                    </div>
                  {/if}
                </div>
              {/each}
            </div>
          {/if}
        </div>
      </div>

      <!-- Pane E: Quick Resume (Re-click Tasks tab) -->
      <div class="hero-pane pane-resume" aria-hidden={heroView !== 'resume'} inert={heroView !== 'resume'}>
        <div class="sm-head">
          <strong class="set-pane-title font-juno-serif">Quick Resume</strong>
          <button
            type="button"
            class="cal-btn cal-close"
            onclick={() => setHeroView('default')}
            title="Close Quick Resume"
            aria-label="Close Quick Resume"
          >×</button>
        </div>

        <div class="sm-card sm-body">
          <button
            type="button"
            class="qr-row qr-study"
            onclick={() => onNavigate?.('study')}
          >
            <span class="qr-badge">Study</span>
            <span class="sm-track-name">
              {studyDueCount > 0 ? `${studyDueCount} flashcard${studyDueCount === 1 ? '' : 's'} due for review` : 'Open Study flashcards'}
            </span>
            <span class="qr-go">→</span>
          </button>

          {#if recentLoading && recentItems.length === 0}
            <p class="sm-empty">Loading recent local studio files…</p>
          {:else if recentItems.length === 0}
            <p class="sm-empty">No recent Word docs, Slides decks, or Songs yet.</p>
          {:else}
            <div class="sm-list">
              {#each recentItems as item (item.id)}
                <button
                  type="button"
                  class="qr-row"
                  onclick={() => onNavigate?.(item.page)}
                  title="Open {item.title} in {item.badge}"
                >
                  <span class="qr-badge kind-{item.kind}">{item.badge}</span>
                  <span class="sm-track-name">{item.title}</span>
                  <span class="qr-go">→</span>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      </div>

      <!-- Pane F: Timer & Alarm Manager (Re-click Alarms tab) -->
      <div class="hero-pane pane-alarms" aria-hidden={heroView !== 'alarms'} inert={heroView !== 'alarms'}>
        <div class="sm-head">
          <strong class="set-pane-title font-juno-serif">Timers &amp; Alarms</strong>
          <button
            type="button"
            class="cal-btn cal-close"
            onclick={() => setHeroView('default')}
            title="Close Timers & Alarms"
            aria-label="Close Timers & Alarms"
          >×</button>
        </div>

        <!-- Quick Countdown Presets -->
        <div class="sm-card sm-controls">
          <div class="sm-ctrl-row">
            <span class="sm-q-lbl">Focus Countdown:</span>
            <button type="button" class="sm-pill" onclick={() => launchCountdownPreset(5)}>5m</button>
            <button type="button" class="sm-pill" onclick={() => launchCountdownPreset(15)}>15m</button>
            <button type="button" class="sm-pill" onclick={() => launchCountdownPreset(25)}>25m</button>
            <button
              type="button"
              class="sm-pill"
              onclick={playSoftChime}
              title="Preview gentle Web Audio chime"
            >🔔 Chime</button>
          </div>
        </div>

        <!-- Full Alarm Editor -->
        <div class="sm-card sm-body">
          <form
            class="sm-pl-form"
            onsubmit={(e) => {
              e.preventDefault();
              addAlarm();
            }}
          >
            <input type="time" class="hub-inp alarm-time-inp" bind:value={newAlarmTime} aria-label="New alarm time" />
            <input type="text" class="hub-inp" bind:value={newAlarmLabel} placeholder="Alarm label…" />
            <button type="submit" class="sm-pill is-on">Add</button>
          </form>

          {#if alarms.length === 0}
            <p class="sm-empty">No alarms set. Add a time above.</p>
          {:else}
            <div class="sm-list">
              {#each alarms as a (a.id)}
                <div class="sm-row">
                  <span class="ev-time">{formatTimeDisplay(a.time, settings.timeFormat)}</span>
                  <span class="sm-track-name">{a.label}</span>
                  <div class="sm-row-acts">
                    <button
                      type="button"
                      class="alarm-sw"
                      class:is-on={a.on}
                      onclick={() => toggleAlarm(a.id)}
                      aria-label="Toggle alarm {a.label}"
                      aria-pressed={a.on}
                    >
                      <span class="alarm-knob"></span>
                    </button>
                    <button
                      type="button"
                      class="sm-act sm-del"
                      onclick={() => deleteAlarm(a.id)}
                      aria-label="Delete alarm {a.label}"
                    >×</button>
                  </div>
                </div>
              {/each}
            </div>
          {/if}
        </div>
      </div>
    </div>

    <!-- Razor-thin 1.5px theme-accent playback progress bar along bottom inner rim -->
    {#if musicPlaying}
      <div class="hero-music-progress" aria-hidden="true">
        <div class="hero-music-progress-fill" style="width: {Math.round((musicSnap?.progress ?? 0) * 100)}%;"></div>
      </div>
    {/if}
  </section>

  <!-- Bottom Row (1fr) split 1.618fr : 1fr -->
  <div class="cmd-bottom-row">
    <!-- Bottom-Left (1.618fr): Interactive Tasks | Calendar | Alarms Hub -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <section
      class="cmd-tile cmd-hub"
      style="--stagger-i: 1;"
      onpointermove={handleTilePointerMove}
    >
      {#if themeFlowActive && settings.liquidThemeFlow}
        <div class="liquid-wash" aria-hidden="true"></div>
      {/if}

      <div class="hub-tabs" role="tablist" aria-label="Command Hub">
        <button
          type="button"
          role="tab"
          aria-selected={hubTab === 'tasks'}
          class="hub-tab"
          class:is-active={hubTab === 'tasks'}
          class:is-hero-cal={heroView === 'resume' && hubTab === 'tasks'}
          title={hubTab === 'tasks' ? 'Click again to toggle Quick Resume in Hero tile' : 'Show tasks'}
          onclick={() => handleHubTabClick('tasks')}
        >
          <span>Tasks</span>{#if hubTab === 'tasks'}<span class="hub-expand-cue" aria-hidden="true">↕</span>{/if}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={hubTab === 'calendar'}
          class="hub-tab"
          class:is-active={hubTab === 'calendar'}
          class:is-hero-cal={heroView === 'calendar' && hubTab === 'calendar'}
          title={hubTab === 'calendar' ? 'Click again to toggle full monthly calendar in Hero tile' : 'Show day schedule'}
          onclick={() => handleHubTabClick('calendar')}
        >
          <span>Calendar</span>{#if hubTab === 'calendar'}<span class="hub-expand-cue" aria-hidden="true">↕</span>{/if}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={hubTab === 'alarms'}
          class="hub-tab"
          class:is-active={hubTab === 'alarms'}
          class:is-hero-cal={heroView === 'alarms' && hubTab === 'alarms'}
          title={hubTab === 'alarms' ? 'Click again to toggle Timer & Alarm Manager in Hero tile' : 'Show alarms'}
          onclick={() => handleHubTabClick('alarms')}
        >
          <span>Alarms</span>{#if hubTab === 'alarms'}<span class="hub-expand-cue" aria-hidden="true">↕</span>{/if}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={hubTab === 'music'}
          class="hub-tab"
          class:is-active={hubTab === 'music'}
          class:is-hero-cal={heroView === 'music' && hubTab === 'music'}
          title={hubTab === 'music' ? 'Click again to open Sound Manager in Hero tile' : 'Show Now Playing controls'}
          onclick={() => handleHubTabClick('music')}
        >
          <span>Music</span>{#if hubTab === 'music'}<span class="hub-expand-cue" aria-hidden="true">↕</span>{/if}
        </button>
      </div>

      <div class="hub-body">
        {#if hubTab === 'tasks'}
          <div class="hub-list">
            {#each tasks as t (t.id)}
              <div class="hub-row">
                <button
                  type="button"
                  class="task-check"
                  class:is-done={t.done}
                  onclick={() => toggleTask(t.id)}
                  aria-label="Toggle task {t.text}"
                >
                  {#if t.done}
                    <svg viewBox="0 0 14 14" width="10" height="10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M2.5 7.2l3 3 6-6.4" />
                    </svg>
                  {/if}
                </button>
                <span class="hub-txt" class:is-done={t.done}>{t.text}</span>
                <button type="button" class="hub-del" onclick={() => deleteTask(t.id)} aria-label="Delete task">×</button>
              </div>
            {/each}
          </div>
          <form
            class="hub-add"
            onsubmit={(e) => {
              e.preventDefault();
              addTask();
            }}
          >
            <input type="text" class="hub-inp" bind:value={newTaskText} placeholder="+ Add task…" />
          </form>

        {:else if hubTab === 'calendar'}
          <div class="hub-list">
            {#if dayEvents.length === 0}
              <p class="hub-empty">No events for {MONTHS_SHORT[selectedDate.getMonth()]} {selectedDayNum}.</p>
            {:else}
              {#each dayEvents as ev (ev.id)}
                <div class="hub-row">
                  <span class="ev-time">{formatTimeDisplay(ev.time, settings.timeFormat)}</span>
                  <span class="hub-txt">{ev.title}</span>
                  <button type="button" class="hub-del" onclick={() => deleteEvent(ev.id)} aria-label="Delete event">×</button>
                </div>
              {/each}
            {/if}
          </div>
          <form
            class="hub-add hub-add-alarm"
            onsubmit={(e) => {
              e.preventDefault();
              addEvent();
            }}
          >
            <input type="time" class="hub-inp alarm-time-inp" bind:value={newEventTime} aria-label="Event time (optional)" title="Optional event time" />
            <input
              type="text"
              class="hub-inp"
              bind:value={newEventTitle}
              placeholder="+ Event on {MONTHS_SHORT[selectedDate.getMonth()]} {selectedDayNum}…"
            />
          </form>

        {:else if hubTab === 'alarms'}
          <div class="hub-list">
            {#each alarms as a (a.id)}
              <div class="hub-row">
                <span class="ev-time">{formatTimeDisplay(a.time, settings.timeFormat)}</span>
                <span class="hub-txt">{a.label}</span>
                <button
                  type="button"
                  class="alarm-sw"
                  class:is-on={a.on}
                  onclick={() => toggleAlarm(a.id)}
                  aria-label="Toggle alarm {a.time}"
                  aria-pressed={a.on}
                >
                  <span class="alarm-knob"></span>
                </button>
                <button type="button" class="hub-del" onclick={() => deleteAlarm(a.id)} aria-label="Delete alarm">×</button>
              </div>
            {/each}
          </div>
          <form
            class="hub-add hub-add-alarm"
            onsubmit={(e) => {
              e.preventDefault();
              addAlarm();
            }}
          >
            <input type="time" class="hub-inp alarm-time-inp" bind:value={newAlarmTime} aria-label="Alarm time" />
            <input type="text" class="hub-inp" bind:value={newAlarmLabel} placeholder="Label…" />
            <button type="submit" class="hub-add-btn" aria-label="Add alarm">+</button>
          </form>

        {:else}
          <!-- Compact Now Playing View (re-click Music tab for Hero Sound Manager) -->
          <div class="hub-music">
            <div class="hm-track-info">
              <span class="hm-track-title" title={musicSnap?.currentTrack?.name ?? 'No track playing'}>
                {musicSnap?.currentTrack?.name ?? 'No track playing'}
              </span>
              <span class="hm-sub">
                {#if activePlaylistObj}
                  {activePlaylistObj.name} ·
                {/if}
                {(musicSnap?.upNext.length ?? 0) > 0
                  ? `${musicSnap?.upNext.length} queued`
                  : `${musicSnap?.tracks.length ?? 0} tracks`}
              </span>
            </div>

            <div class="hm-transport">
              <button
                type="button"
                class="hm-btn"
                onclick={() => musicPlayer?.prev()}
                disabled={(musicSnap?.tracks.length ?? 0) === 0}
                title="Previous track"
                aria-label="Previous track"
              >⏮</button>
              <button
                type="button"
                class="hm-btn hm-play"
                class:is-on={musicPlaying}
                onclick={() => onToggleMusic?.()}
                disabled={(musicSnap?.tracks.length ?? 0) === 0}
                title={musicPlaying ? 'Pause' : 'Play'}
                aria-label={musicPlaying ? 'Pause music' : 'Play music'}
              >{musicPlaying ? '⏸' : '▶'}</button>
              <button
                type="button"
                class="hm-btn"
                onclick={() => musicPlayer?.next()}
                disabled={(musicSnap?.tracks.length ?? 0) === 0}
                title="Next track"
                aria-label="Next track"
              >⏭</button>
            </div>

            <div class="hm-chips">
              <button
                type="button"
                class="sm-pill"
                class:is-on={Boolean(musicSnap?.shuffle)}
                onclick={() => onSetMusicShuffle?.(!musicSnap?.shuffle)}
                title="Toggle shuffle"
              >Shuf</button>
              <button
                type="button"
                class="sm-pill"
                class:is-on={(musicSnap?.repeatMode ?? 'all') !== 'off'}
                onclick={() => musicPlayer?.cycleRepeatMode()}
                title="Cycle loop/replay mode"
              >{repeatLabel}</button>
              <button
                type="button"
                class="sm-pill"
                class:is-on={heroView === 'music'}
                onclick={() => setHeroView(heroView === 'music' ? 'default' : 'music')}
                title="Open Sound Manager in Hero tile"
              >{heroView === 'music' ? 'Close' : 'Library ↑'}</button>
            </div>
          </div>
        {/if}
      </div>
    </section>

    <!-- Bottom-Right (1fr): Split 1fr : 1.618fr vertically -->
    <div class="cmd-right-col">
      <!-- Top (1fr): All 3 Date Mini-Tiles (Day, Weekday, Month/Year) toggle Hero Calendar -->
      <div class="cmd-date-cluster">
        <div class="cmd-day-stack">
          <button
            type="button"
            class="cmd-tile cmd-day-num"
            class:is-date-pulse={datePulseActive && settings.tileReactions}
            style="--stagger-i: 2;"
            title="Toggle monthly calendar in Hero tile"
            onpointermove={handleTilePointerMove}
            onclick={() => {
              hubTab = 'calendar';
              setHeroView(heroView === 'calendar' ? 'default' : 'calendar');
            }}
          >
            {#if themeFlowActive && settings.liquidThemeFlow}
              <div class="liquid-wash" aria-hidden="true"></div>
            {/if}
            <span class="day-big font-juno-serif">{selectedDayNum}</span>
          </button>
          <button
            type="button"
            class="cmd-tile cmd-weekday"
            class:is-date-pulse={datePulseActive && settings.tileReactions}
            style="--stagger-i: 3;"
            title="Toggle monthly calendar in Hero tile"
            onpointermove={handleTilePointerMove}
            onclick={() => {
              hubTab = 'calendar';
              setHeroView(heroView === 'calendar' ? 'default' : 'calendar');
            }}
          >
            {#if themeFlowActive && settings.liquidThemeFlow}
              <div class="liquid-wash" aria-hidden="true"></div>
            {/if}
            <span class="weekday-lbl">{selectedWeekday}</span>
          </button>
        </div>

        <button
          type="button"
          class="cmd-tile cmd-month-tile"
          class:is-date-pulse={datePulseActive && settings.tileReactions}
          style="--stagger-i: 4;"
          title="Toggle monthly calendar in Hero tile"
          onpointermove={handleTilePointerMove}
          onclick={() => {
            hubTab = 'calendar';
            setHeroView(heroView === 'calendar' ? 'default' : 'calendar');
          }}
        >
          {#if themeFlowActive && settings.liquidThemeFlow}
            <div class="liquid-wash" aria-hidden="true"></div>
          {/if}
          <span class="month-code">{MONTHS_SHORT[selectedDate.getMonth()]}</span>
          <span class="year-code">{selectedDate.getFullYear()}</span>
        </button>
      </div>

      <!-- Bottom (1.618fr): Dual Battery + Pomodoro Liquid Ring -->
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <section
        class="cmd-tile cmd-power"
        style="--stagger-i: 5;"
        onpointermove={handleTilePointerMove}
      >
        {#if settings.panelStyle === 'liquid_waves'}
          <canvas bind:this={powerCanvasEl} class="wave-canvas" aria-hidden="true"></canvas>
        {/if}
        {#if themeFlowActive && settings.liquidThemeFlow}
          <div class="liquid-wash" aria-hidden="true"></div>
        {/if}

        <div class="power-inner">
          <button
            type="button"
            class="power-ring-btn"
            onclick={() => {
              powerMode = powerMode === 'battery' ? 'pomodoro' : 'battery';
              drawWavesOnce();
            }}
            title={powerMode === 'battery' ? 'Switch to 25-min Focus / Pomodoro Timer' : 'Switch back to live Battery %'}
            aria-label={powerMode === 'battery' ? 'Switch to Pomodoro timer' : 'Switch to Battery readout'}
          >
            <svg viewBox="0 0 56 56" width="54" height="54" class="power-svg">
              <circle cx="28" cy="28" r="22" class="ring-track" />
              <circle
                cx="28"
                cy="28"
                r="22"
                class="ring-fill"
                stroke-dasharray={powerCircumference}
                stroke-dashoffset={powerDashOffset}
              />
            </svg>
            <span class="power-val" class:is-pomo={powerMode === 'pomodoro'}>
              {powerMode === 'pomodoro' ? pomoDisplay : `${powerPct}%`}
            </span>
          </button>

          {#if powerMode === 'pomodoro'}
            <div class="pomo-ctrls">
              <button
                type="button"
                class="pomo-btn"
                class:is-on={pomoRunning}
                onclick={togglePomodoroRun}
                title={pomoRunning ? 'Pause focus timer' : 'Start focus timer'}
              >
                {pomoRunning ? 'Pause' : 'Start'}
              </button>
              <button
                type="button"
                class="pomo-btn"
                onclick={() => resetPomodoro()}
                title="Reset focus timer"
              >
                ↺
              </button>
            </div>
          {:else}
            <span class="power-lbl">{powerCharging ? '⚡ Charging' : 'Power'}</span>
          {/if}
        </div>
      </section>
    </div>
  </div>
</aside>

<style>
  .cmd-slab {
    width: 100%;
    max-width: 472px;
    aspect-ratio: 1 / 1.18;
    --cmd-gap: 10px;
    --glass-tile: rgba(var(--panel-rgb), 0.42);
    --glass-rim: rgba(var(--accent-rgb), 0.24);
    --glass-rim-top: rgba(255, 255, 255, 0.16);
    display: grid;
    grid-template-rows: 1.618fr 1fr;
    gap: var(--cmd-gap);
    padding: var(--cmd-gap);
    border-radius: 22px;
    position: relative;
    background: rgba(var(--panel-rgb), 0.34);
    border: 0.8px solid rgba(var(--accent-rgb), 0.28);
    box-shadow:
      0 20px 44px rgba(var(--bg-rgb), 0.36),
      inset 0 1px 0 var(--glass-highlight);
    backdrop-filter: blur(18px) saturate(130%);
    -webkit-backdrop-filter: blur(18px) saturate(130%);
    user-select: none;
  }

  .cmd-slab.is-empty-glass {
    background: rgba(var(--panel-rgb), 0.16);
    --glass-tile: rgba(var(--panel-rgb), 0.2);
  }

  :global(html[data-scheme='light']) .cmd-slab {
    background: rgba(var(--panel-rgb), 0.56);
    border-color: rgba(var(--accent-rgb), 0.42);
    --glass-tile: rgba(255, 255, 255, 0.62);
    --glass-rim: rgba(var(--accent-rgb), 0.38);
    --glass-rim-top: rgba(255, 255, 255, 0.9);
    box-shadow:
      0 18px 40px rgba(15, 32, 54, 0.14),
      inset 0 1px 0 rgba(255, 255, 255, 0.85);
  }

  /* Base Golden Ratio Tile */
  .cmd-tile {
    position: relative;
    overflow: hidden;
    border-radius: 15px;
    background: var(--glass-tile);
    border: 0.8px solid var(--glass-rim);
    box-shadow: inset 0 1px 0 var(--glass-rim-top);
    transition:
      transform 0.42s cubic-bezier(0.45, 0, 0.25, 1),
      border-color 0.28s ease,
      background-color 0.45s ease;
    --mx: 50%;
    --my: 50%;
  }

  /* Pointer-tracking radial glass sheen */
  .cmd-tile::after {
    content: '';
    position: absolute;
    inset: 0;
    pointer-events: none;
    opacity: 0;
    background: radial-gradient(
      170px circle at var(--mx) var(--my),
      rgba(var(--accent-rgb), 0.22),
      transparent 72%
    );
    transition: opacity 0.24s ease;
    z-index: 4;
  }

  .cmd-slab:not(.no-reactions) .cmd-tile:hover::after {
    opacity: 1;
  }

  .cmd-slab:not(.no-reactions) .cmd-tile:hover {
    border-color: rgba(var(--accent-rgb), 0.46);
  }

  /* Neighboring Tile Kinetic Recoil on Hero toggle */
  .cmd-slab.is-recoil .cmd-tile:not(.cmd-hero) {
    animation: cmdTileRecoil 0.46s ease-in-out both;
    animation-delay: calc(var(--stagger-i, 1) * 32ms);
  }

  @keyframes cmdTileRecoil {
    0% {
      transform: translate3d(0, 0, 0) scale(1);
    }
    38% {
      transform: translate3d(0, 3px, 0) scale(0.982);
    }
    100% {
      transform: translate3d(0, 0, 0) scale(1);
    }
  }

  /* Pulse reaction on Date / Weekday / Month tiles when selecting a calendar day */
  .cmd-tile.is-date-pulse {
    animation: cmdDatePulse 0.4s ease-in-out;
  }

  @keyframes cmdDatePulse {
    0% {
      transform: scale(1);
    }
    40% {
      transform: scale(1.045);
      border-color: var(--brand);
    }
    100% {
      transform: scale(1);
    }
  }

  /* Liquid Theme Flow: staggered curved meniscus wash + tile buoyancy */
  .cmd-slab.is-theme-flow .cmd-tile {
    animation: cmdTileBuoyancy 0.86s ease-in-out both;
    animation-delay: calc(var(--stagger-i, 0) * 58ms);
  }

  @keyframes cmdTileBuoyancy {
    0% {
      transform: translate3d(0, 0, 0);
    }
    42% {
      transform: translate3d(0, -3.5px, 0);
    }
    100% {
      transform: translate3d(0, 0, 0);
    }
  }

  .liquid-wash {
    position: absolute;
    inset: -24% -16%;
    z-index: 6;
    pointer-events: none;
    border-radius: 42% 48% 40% 46%;
    background: linear-gradient(
      180deg,
      rgba(var(--brand-rgb), 0.34) 0%,
      rgba(var(--accent-rgb), 0.24) 55%,
      transparent 100%
    );
    animation: cmdLiquidMeniscus 0.86s ease-in-out both;
    animation-delay: calc(var(--stagger-i, 0) * 58ms);
  }

  @keyframes cmdLiquidMeniscus {
    0% {
      transform: translateY(115%) scaleX(1.08);
      opacity: 0;
    }
    28% {
      opacity: 0.95;
    }
    72% {
      opacity: 0.65;
    }
    100% {
      transform: translateY(-115%) scaleX(0.96);
      opacity: 0;
    }
  }

  .wave-canvas {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 1;
  }

  /* Hero Pane Transitions */
  .cmd-hero {
    display: flex;
    flex-direction: column;
  }

  .hero-pane-stage {
    position: relative;
    flex: 1;
    width: 100%;
    height: 100%;
    z-index: 2;
  }

  .hero-pane {
    position: absolute;
    inset: 0;
    padding: 13px 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }

  /* Instant (when Pane Transitions OFF) */
  .hero-pane-stage.tr-none .hero-pane {
    opacity: 0;
    pointer-events: none;
  }
  .hero-pane-stage.tr-none.view-default .pane-main,
  .hero-pane-stage.tr-none.view-calendar .pane-calendar,
  .hero-pane-stage.tr-none.view-settings .pane-settings,
  .hero-pane-stage.tr-none.view-music .pane-music,
  .hero-pane-stage.tr-none.view-resume .pane-resume,
  .hero-pane-stage.tr-none.view-alarms .pane-alarms {
    opacity: 1;
    pointer-events: auto;
  }

  /* Glass Panes vertical slide (0.48s ease-in-out) */
  .hero-pane-stage.tr-panes .hero-pane {
    transition:
      transform 0.48s ease-in-out,
      opacity 0.42s ease-in-out;
    transform: translateY(112%);
    opacity: 0;
    pointer-events: none;
  }
  .hero-pane-stage.tr-panes.view-default .pane-main {
    transform: translateY(0%);
    opacity: 1;
    pointer-events: auto;
  }
  .hero-pane-stage.tr-panes.view-calendar .pane-main,
  .hero-pane-stage.tr-panes.view-settings .pane-main,
  .hero-pane-stage.tr-panes.view-music .pane-main,
  .hero-pane-stage.tr-panes.view-resume .pane-main,
  .hero-pane-stage.tr-panes.view-alarms .pane-main {
    transform: translateY(-112%);
    opacity: 0;
    pointer-events: none;
  }
  .hero-pane-stage.tr-panes.view-calendar .pane-calendar,
  .hero-pane-stage.tr-panes.view-settings .pane-settings,
  .hero-pane-stage.tr-panes.view-music .pane-music,
  .hero-pane-stage.tr-panes.view-resume .pane-resume,
  .hero-pane-stage.tr-panes.view-alarms .pane-alarms {
    transform: translateY(0%);
    opacity: 1;
    pointer-events: auto;
  }

  /* Specular glass sweep highlight during Glass Panes slide */
  .glass-sweep {
    position: absolute;
    inset: -30% -20%;
    z-index: 5;
    pointer-events: none;
    background: linear-gradient(
      180deg,
      transparent 0%,
      rgba(255, 255, 255, 0.18) 48%,
      rgba(var(--accent-rgb), 0.24) 52%,
      transparent 100%
    );
  }
  .glass-sweep.dir-open {
    animation: cmdGlassSweepUp 0.48s ease-in-out both;
  }
  .glass-sweep.dir-close {
    animation: cmdGlassSweepDown 0.48s ease-in-out both;
  }
  @keyframes cmdGlassSweepUp {
    0% {
      transform: translateY(105%);
      opacity: 0;
    }
    45% {
      opacity: 0.9;
    }
    100% {
      transform: translateY(-105%);
      opacity: 0;
    }
  }
  @keyframes cmdGlassSweepDown {
    0% {
      transform: translateY(-105%);
      opacity: 0;
    }
    45% {
      opacity: 0.9;
    }
    100% {
      transform: translateY(105%);
      opacity: 0;
    }
  }

  /* Ease In-Out depth dissolve (0.44s ease-in-out, GPU-composited scale + opacity) */
  .hero-pane-stage.tr-ease .hero-pane {
    transition:
      transform 0.44s ease-in-out,
      opacity 0.44s ease-in-out;
    transform: scale(0.95);
    opacity: 0;
    pointer-events: none;
  }
  .hero-pane-stage.tr-ease.view-default .pane-main,
  .hero-pane-stage.tr-ease.view-calendar .pane-calendar,
  .hero-pane-stage.tr-ease.view-settings .pane-settings,
  .hero-pane-stage.tr-ease.view-music .pane-music,
  .hero-pane-stage.tr-ease.view-resume .pane-resume,
  .hero-pane-stage.tr-ease.view-alarms .pane-alarms {
    transform: scale(1);
    opacity: 1;
    pointer-events: auto;
  }

  /* Hero Settings Menu Pane */
  .pane-settings {
    padding: 10px 11px;
    gap: 8px;
    justify-content: flex-start;
  }
  .set-pane-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-shrink: 0;
  }
  .set-pane-title {
    font-size: 14px;
    letter-spacing: 0.06em;
    color: var(--ink);
    font-weight: 500;
  }
  .set-pane-scroll {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    overflow-x: hidden;
    display: flex;
    flex-direction: column;
    gap: var(--cmd-gap);
    padding: 0 3px 8px 0;
    user-select: text;
    font-size: 11.5px;
    scrollbar-width: thin;
  }
  .set-pane-scroll :global(.cmd-set-card) {
    position: relative;
    flex: 0 0 auto;
    flex-shrink: 0;
    overflow: hidden;
    border-radius: 14px;
    padding: 10px 11px;
    background: var(--glass-tile);
    border: 0.8px solid var(--glass-rim);
    box-shadow: inset 0 1px 0 var(--glass-rim-top);
    display: flex;
    flex-direction: column;
    gap: 8px;
    transition: border-color 0.24s ease, background-color 0.35s ease;
    --mx: 50%;
    --my: 50%;
  }
  .set-pane-scroll :global(.cmd-set-card::after) {
    content: '';
    position: absolute;
    inset: 0;
    pointer-events: none;
    opacity: 0;
    background: radial-gradient(
      150px circle at var(--mx) var(--my),
      rgba(var(--accent-rgb), 0.18),
      transparent 72%
    );
    transition: opacity 0.22s ease;
  }
  .cmd-slab:not(.no-reactions) .set-pane-scroll :global(.cmd-set-card:hover::after) {
    opacity: 1;
  }
  .cmd-slab:not(.no-reactions) .set-pane-scroll :global(.cmd-set-card:hover) {
    border-color: rgba(var(--accent-rgb), 0.46);
  }
  .set-pane-scroll :global(.cmd-set-title) {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .set-pane-scroll :global(.cmd-theme-grid) {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 5px;
  }
  .set-pane-scroll :global(.cmd-theme-btn) {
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
  :global(html[data-scheme='light']) .set-pane-scroll :global(.cmd-theme-btn) {
    background: rgba(255, 255, 255, 0.72);
  }
  .set-pane-scroll :global(.cmd-theme-btn.active) {
    border-color: var(--brand);
    background: rgba(var(--brand-rgb), 0.26);
    font-weight: 600;
  }
  .set-pane-scroll :global(.cmd-theme-dot) {
    width: 11px;
    height: 11px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .set-pane-scroll :global(.cmd-theme-lbl) {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  /* Hero Main Content */
  .hero-top-row {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 10px;
  }
  .hero-brand {
    display: flex;
    flex-direction: column;
    gap: 2px;
    text-align: left;
  }
  .hero-brand-name {
    font-size: 16px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--ink);
    line-height: 1.1;
  }
  .hero-theme-name {
    font-size: 11px;
    color: var(--muted);
    letter-spacing: 0.04em;
  }

  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    padding: 3px 5px;
    border-radius: 999px;
    background: rgba(var(--bg-rgb), 0.28);
    border: 0.8px solid rgba(var(--accent-rgb), 0.3);
  }
  :global(html[data-scheme='light']) .status-pill {
    background: rgba(255, 255, 255, 0.72);
    border-color: rgba(var(--accent-rgb), 0.42);
  }
  .sp-toggle {
    width: 24px;
    height: 24px;
    border-radius: 50%;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--muted);
    transition: background-color 0.2s ease, color 0.2s ease;
  }
  .sp-toggle:hover {
    background: rgba(var(--accent-rgb), 0.16);
    color: var(--ink);
  }
  .sp-toggle.is-on {
    background: rgba(var(--brand-rgb), 0.28);
    color: var(--ink);
  }
  :global(html[data-scheme='light']) .sp-toggle.is-on {
    background: var(--brand);
    color: var(--brand-ink);
  }

  .hero-bottom-row {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 10px;
  }
  .hero-hint-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 10.5px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.26);
    border: 0.8px solid rgba(var(--accent-rgb), 0.22);
  }
  :global(html[data-scheme='light']) .hero-hint-chip {
    background: rgba(255, 255, 255, 0.7);
  }
  .dot-live {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--ok, #34d399);
  }

  .weather-card {
    padding: 7px 11px;
    border-radius: 12px;
    background: rgba(var(--bg-rgb), 0.28);
    border: 0.8px solid rgba(var(--accent-rgb), 0.24);
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 2px;
    color: var(--ink);
  }
  :global(html[data-scheme='light']) .weather-card {
    background: rgba(255, 255, 255, 0.76);
  }
  .weather-top {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .weather-temp {
    font-size: 16px;
    font-weight: 600;
    line-height: 1;
  }
  .weather-desc {
    font-size: 10px;
    color: var(--muted);
  }

  /* Hero Monthly Calendar */
  .pane-calendar {
    padding: 10px 12px;
    gap: 5px;
    justify-content: flex-start;
  }
  .cal-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .cal-month-lbl {
    font-size: 13px;
    color: var(--ink);
    font-weight: 500;
  }
  .cal-nav {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .cal-btn {
    min-width: 22px;
    height: 22px;
    padding: 0 6px;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.28);
    border: 0.8px solid rgba(var(--accent-rgb), 0.24);
  }
  :global(html[data-scheme='light']) .cal-btn {
    background: rgba(255, 255, 255, 0.74);
  }
  .cal-btn:hover {
    background: rgba(var(--brand-rgb), 0.24);
  }
  .cal-today {
    font-size: 10px;
  }
  .cal-weekdays {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    text-align: center;
    font-size: 9.5px;
    color: var(--muted);
    letter-spacing: 0.06em;
  }
  .cal-grid {
    flex: 1;
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    grid-template-rows: repeat(6, 1fr);
    gap: 2px;
  }
  .cal-cell {
    position: relative;
    border-radius: 7px;
    font-size: 11px;
    color: var(--ink);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    line-height: 1;
    transition: background-color 0.16s ease, color 0.16s ease;
  }
  .cal-cell:hover {
    background: rgba(var(--accent-rgb), 0.16);
  }
  .cal-cell.is-out {
    opacity: 0.36;
  }
  .cal-cell.is-today {
    border: 0.8px solid var(--accent);
  }
  .cal-cell.is-selected {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .cal-dot {
    width: 3.5px;
    height: 3.5px;
    border-radius: 50%;
    background: var(--accent);
    position: absolute;
    bottom: 2px;
  }
  .cal-cell.is-selected .cal-dot {
    background: var(--brand-ink);
  }

  /* Bottom Row (1fr) split 1.618fr : 1fr */
  .cmd-bottom-row {
    display: grid;
    grid-template-columns: 1.618fr 1fr;
    gap: var(--cmd-gap);
    min-height: 0;
  }

  /* Bottom-Left Hub */
  .cmd-hub {
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .hub-tabs {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    border-bottom: 0.8px solid rgba(var(--accent-rgb), 0.2);
    position: relative;
    z-index: 2;
  }
  .hub-tab {
    padding: 7px 2px;
    font-size: 10px;
    font-weight: 500;
    letter-spacing: 0.02em;
    color: var(--muted);
    border-right: 0.8px solid rgba(var(--accent-rgb), 0.16);
    transition: background-color 0.2s ease, color 0.2s ease;
    white-space: nowrap;
  }
  .hub-tab:last-child {
    border-right: none;
  }
  .hub-tab:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.08);
  }
  .hub-tab.is-active {
    color: var(--ink);
    background: rgba(var(--brand-rgb), 0.22);
    font-weight: 600;
  }
  .hub-tab.is-hero-cal {
    background: var(--brand);
    color: var(--brand-ink);
  }

  .hub-body {
    flex: 1;
    min-height: 0;
    padding: 7px 9px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 5px;
    position: relative;
    z-index: 2;
  }
  .hub-list {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .hub-row {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: var(--ink);
  }
  .hub-txt {
    flex: 1;
    min-width: 0;
    text-align: left;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .hub-txt.is-done {
    text-decoration: line-through;
    color: var(--muted);
  }
  .hub-empty {
    margin: auto 0;
    font-size: 10.5px;
    color: var(--muted);
    text-align: center;
  }
  .task-check {
    width: 14px;
    height: 14px;
    border-radius: 4px;
    border: 0.9px solid rgba(var(--accent-rgb), 0.5);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    color: var(--brand-ink);
  }
  .task-check.is-done {
    background: var(--brand);
    border-color: var(--brand);
  }
  .ev-time {
    font-size: 10px;
    font-variant-numeric: tabular-nums;
    color: var(--accent);
    flex-shrink: 0;
  }
  .hub-del {
    font-size: 12px;
    color: var(--muted);
    opacity: 0.45;
    padding: 0 3px;
  }
  .hub-row:hover .hub-del {
    opacity: 1;
    color: var(--danger-soft);
  }
  .alarm-sw {
    width: 26px;
    height: 14px;
    border-radius: 999px;
    background: rgba(var(--bg-rgb), 0.36);
    border: 0.8px solid rgba(var(--accent-rgb), 0.3);
    position: relative;
    flex-shrink: 0;
    transition: background-color 0.2s ease;
  }
  .alarm-sw.is-on {
    background: var(--brand);
    border-color: var(--brand);
  }
  .alarm-knob {
    position: absolute;
    top: 1.5px;
    left: 2px;
    width: 9.5px;
    height: 9.5px;
    border-radius: 50%;
    background: var(--ink);
    transition: transform 0.2s ease;
  }
  .alarm-sw.is-on .alarm-knob {
    transform: translateX(11px);
    background: var(--brand-ink);
  }

  .hub-add {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .hub-inp {
    width: 100%;
    min-width: 0;
    padding: 4px 7px;
    border-radius: 8px;
    font-size: 10.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.24);
    border: 0.8px solid rgba(var(--accent-rgb), 0.22);
    outline: none;
  }
  :global(html[data-scheme='light']) .hub-inp {
    background: rgba(255, 255, 255, 0.78);
  }
  .hub-inp:focus {
    border-color: var(--brand);
  }
  .alarm-time-inp {
    width: 68px;
    flex-shrink: 0;
    padding: 3px 4px;
  }
  .hub-add-btn {
    padding: 3px 7px;
    border-radius: 7px;
    font-size: 11px;
    background: rgba(var(--brand-rgb), 0.26);
    color: var(--ink);
  }

  /* Bottom-Right Column (1fr : 1.618fr vertically) */
  .cmd-right-col {
    display: grid;
    grid-template-rows: 1fr 1.618fr;
    gap: var(--cmd-gap);
    min-height: 0;
  }

  .cmd-date-cluster {
    display: grid;
    grid-template-columns: 1fr 1.618fr;
    gap: var(--cmd-gap);
    min-height: 0;
  }

  .cmd-day-stack {
    display: grid;
    grid-template-rows: 1.618fr 1fr;
    gap: var(--cmd-gap);
    min-height: 0;
  }

  .cmd-day-num,
  .cmd-weekday,
  .cmd-month-tile {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    border-radius: 12px;
  }
  .day-big {
    font-size: 20px;
    line-height: 1;
    color: var(--ink);
    position: relative;
    z-index: 2;
  }
  .weekday-lbl {
    font-size: 9px;
    letter-spacing: 0.14em;
    color: var(--accent);
    font-weight: 600;
    position: relative;
    z-index: 2;
  }
  .cmd-month-tile {
    gap: 1px;
    cursor: pointer;
  }
  .month-code {
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.14em;
    color: var(--ink);
    position: relative;
    z-index: 2;
  }
  .year-code {
    font-size: 10px;
    letter-spacing: 0.08em;
    color: var(--muted);
    position: relative;
    z-index: 2;
  }

  /* Power Tile (1.618fr) */
  .cmd-power {
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .power-inner {
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
  }
  .power-ring-wrap {
    position: relative;
    width: 54px;
    height: 54px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .power-svg {
    transform: rotate(-90deg);
  }
  .ring-track {
    fill: none;
    stroke: rgba(var(--accent-rgb), 0.22);
    stroke-width: 3.2;
  }
  .ring-fill {
    fill: none;
    stroke: var(--brand);
    stroke-width: 3.2;
    stroke-linecap: round;
    transition: stroke-dashoffset 0.5s ease;
  }
  .power-val {
    position: absolute;
    font-size: 11.5px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--ink);
  }
  .power-lbl {
    font-size: 9.5px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
  }

  .cmd-slab :focus-visible {
    outline: 2px solid var(--brand);
    outline-offset: 2px;
  }

  @media (max-width: 1024px) {
    .cmd-slab {
      max-width: 100%;
      min-height: 460px;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .cmd-slab *,
    .cmd-slab *::before,
    .cmd-slab *::after {
      animation: none !important;
      transition: none !important;
    }
  }

  /* Integrated Hero Sound Manager & Hub Now Playing */
  .pane-music {
    padding: 10px 11px;
    gap: 6px;
    justify-content: flex-start;
  }
  .sm-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    flex-shrink: 0;
  }
  .sm-title-wrap {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }
  .sm-pl-badge {
    font-size: 9.5px;
    padding: 1px 6px;
    border-radius: 999px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.34);
    background: rgba(var(--brand-rgb), 0.16);
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 110px;
  }
  .sm-card {
    border-radius: 11px;
    padding: 6px 8px;
    background: var(--glass-tile);
    border: 0.8px solid var(--glass-rim);
    box-shadow: inset 0 1px 0 var(--glass-rim-top);
  }
  .sm-controls {
    display: flex;
    flex-direction: column;
    gap: 5px;
    flex-shrink: 0;
  }
  .sm-ctrl-row {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }
  .sm-pill {
    font-size: 9.5px;
    padding: 2px 7px;
    border-radius: 999px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.28);
    background: rgba(var(--panel-rgb), 0.28);
    color: var(--ink);
    cursor: pointer;
    transition: background 0.2s ease, border-color 0.2s ease, color 0.2s ease;
  }
  .sm-pill:hover {
    border-color: rgba(var(--accent-rgb), 0.55);
  }
  .sm-pill.is-on {
    background: var(--brand);
    border-color: var(--brand);
    color: var(--brand-ink);
  }
  .sm-vol-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .sm-mute-btn {
    font-size: 11px;
    line-height: 1;
    padding: 2px 4px;
    border-radius: 6px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.22);
    background: transparent;
    color: var(--ink);
    cursor: pointer;
  }
  .sm-vol-slider {
    flex: 1;
    height: 4px;
    accent-color: var(--brand);
    cursor: pointer;
  }
  .sm-vol-pct {
    font-size: 9.5px;
    font-variant-numeric: tabular-nums;
    color: var(--muted);
    min-width: 28px;
    text-align: right;
  }
  .sm-subtabs {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 4px;
    flex-shrink: 0;
  }
  .sm-subtab {
    font-size: 10px;
    padding: 3px 5px;
    border-radius: 8px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.22);
    background: rgba(var(--panel-rgb), 0.2);
    color: var(--muted);
    cursor: pointer;
    transition: all 0.2s ease;
  }
  .sm-subtab.is-active {
    background: rgba(var(--brand-rgb), 0.22);
    border-color: rgba(var(--brand-rgb), 0.65);
    color: var(--ink);
    font-weight: 600;
  }
  .sm-body {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 5px;
    scrollbar-width: thin;
  }
  .sm-list {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .sm-track-wrap {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .sm-row {
    display: flex;
    align-items: center;
    gap: 5px;
    padding: 3px 5px;
    border-radius: 7px;
    border: 0.8px solid transparent;
    transition: background 0.16s ease, border-color 0.16s ease;
  }
  .sm-row:hover {
    background: rgba(var(--accent-rgb), 0.1);
  }
  .sm-row.is-current {
    background: rgba(var(--brand-rgb), 0.16);
    border-color: rgba(var(--brand-rgb), 0.45);
  }
  .sm-track-play {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 5px;
    text-align: left;
    background: transparent;
    border: none;
    padding: 0;
    color: var(--ink);
    cursor: pointer;
  }
  .sm-play-dot {
    font-size: 10px;
    color: var(--brand);
    flex-shrink: 0;
  }
  .sm-track-name {
    font-size: 10.5px;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex: 1;
    min-width: 0;
  }
  .sm-row-acts {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    flex-shrink: 0;
  }
  .sm-act {
    font-size: 9px;
    padding: 1px 5px;
    border-radius: 5px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.28);
    background: rgba(var(--panel-rgb), 0.25);
    color: var(--ink);
    cursor: pointer;
  }
  .sm-act:hover:not(:disabled) {
    border-color: var(--brand);
  }
  .sm-act:disabled {
    opacity: 0.35;
    cursor: default;
  }
  .sm-act.is-on {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--brand);
  }
  .sm-act.sm-del:hover {
    border-color: var(--danger);
    color: var(--danger);
  }
  .sm-pl-pick {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    padding: 3px 6px 4px;
    border-radius: 7px;
    background: rgba(var(--bg-rgb), 0.18);
  }
  .sm-q-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .sm-q-lbl,
  .sm-q-idx {
    font-size: 9.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .sm-pl-form {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .sm-pl-songs {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 2px 6px 4px 16px;
  }
  .sm-pl-song-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 5px;
  }
  .sm-pl-song-btn {
    flex: 1;
    min-width: 0;
    text-align: left;
    font-size: 10px;
    color: var(--muted);
    background: transparent;
    border: none;
    padding: 1px 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    cursor: pointer;
  }
  .sm-pl-song-btn:hover {
    color: var(--ink);
  }
  .sm-empty,
  .sm-empty-inline {
    margin: 4px 0;
    font-size: 10px;
    color: var(--muted);
    line-height: 1.45;
  }

  /* Hub Music Tab: Compact Now Playing */
  .hub-music {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 6px;
    padding: 2px 0;
  }
  .hm-track-info {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }
  .hm-track-title {
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .hm-sub {
    font-size: 9.5px;
    color: var(--muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .hm-transport {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
  }
  .hm-btn {
    width: 28px;
    height: 24px;
    border-radius: 999px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.3);
    background: rgba(var(--panel-rgb), 0.3);
    color: var(--ink);
    font-size: 10.5px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }
  .hm-btn.hm-play {
    width: 34px;
    height: 26px;
  }
  .hm-btn.is-on {
    background: var(--brand);
    border-color: var(--brand);
    color: var(--brand-ink);
  }
  .hm-btn:disabled {
    opacity: 0.38;
    cursor: default;
  }
  .hm-chips {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 4px;
    flex-wrap: wrap;
  }

  :global(html[data-scheme='light']) .sm-card {
    background: rgba(255, 255, 255, 0.72);
    border-color: rgba(var(--accent-rgb), 0.38);
  }
  :global(html[data-scheme='light']) .sm-pill,
  :global(html[data-scheme='light']) .sm-act,
  :global(html[data-scheme='light']) .hm-btn {
    background: rgba(255, 255, 255, 0.78);
    border-color: rgba(var(--accent-rgb), 0.42);
    color: var(--ink);
  }
  :global(html[data-scheme='light']) .sm-pill.is-on,
  :global(html[data-scheme='light']) .sm-act.is-on,
  :global(html[data-scheme='light']) .hm-btn.is-on,
  :global(html[data-scheme='light']) .pomo-btn.is-on {
    background: var(--brand);
    border-color: var(--brand);
    color: var(--brand-ink);
  }

  /* Idle Hero Live Clock, Local Status, Quick Resume, Timers & Progress Rim */
  .hero-status-col {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 5px;
  }
  .dot-live.is-online {
    background: var(--ok);
    box-shadow: 0 0 6px var(--ok);
  }
  .dot-live.is-offline {
    background: var(--muted);
    box-shadow: none;
  }
  .study-due-pill {
    padding: 3px 8px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 600;
    color: var(--ink);
    background: rgba(var(--brand-rgb), 0.22);
    border: 0.8px solid rgba(var(--brand-rgb), 0.55);
    cursor: pointer;
    transition: background-color 0.2s ease, transform 0.16s ease;
  }
  .study-due-pill:hover {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .clock-card {
    padding: 8px 12px;
    border-radius: 13px;
    background: rgba(var(--bg-rgb), 0.28);
    border: 0.8px solid rgba(var(--accent-rgb), 0.28);
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 2px;
  }
  :global(html[data-scheme='light']) .clock-card {
    background: rgba(255, 255, 255, 0.72);
    border-color: rgba(var(--accent-rgb), 0.38);
  }
  .clock-time-row {
    display: flex;
    align-items: baseline;
    gap: 4px;
    line-height: 1;
  }
  .clock-digits {
    font-size: 26px;
    font-weight: 400;
    letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums;
    color: var(--ink);
  }
  .clock-period {
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--accent);
  }
  .clock-date-sub {
    font-size: 9.5px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
  }

  .pane-resume,
  .pane-alarms {
    padding: 10px 11px;
    gap: 6px;
    justify-content: flex-start;
  }
  .qr-row {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 5px 7px;
    border-radius: 8px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.22);
    background: rgba(var(--panel-rgb), 0.24);
    color: var(--ink);
    text-align: left;
    cursor: pointer;
    transition: background-color 0.16s ease, border-color 0.16s ease;
  }
  .qr-row:hover {
    background: rgba(var(--brand-rgb), 0.16);
    border-color: rgba(var(--brand-rgb), 0.5);
  }
  .qr-study {
    background: rgba(var(--brand-rgb), 0.14);
    border-color: rgba(var(--brand-rgb), 0.4);
  }
  .qr-badge {
    font-size: 9px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 1px 6px;
    border-radius: 999px;
    background: rgba(var(--accent-rgb), 0.18);
    color: var(--ink);
    flex-shrink: 0;
  }
  .qr-go {
    font-size: 11px;
    color: var(--muted);
    flex-shrink: 0;
  }

  .hero-music-progress {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 1.5px;
    background: rgba(var(--accent-rgb), 0.18);
    z-index: 6;
    pointer-events: none;
  }
  .hero-music-progress-fill {
    height: 100%;
    background: var(--brand);
    transition: width 0.25s linear;
  }

  .hub-expand-cue {
    margin-left: 2px;
    font-size: 8.5px;
    opacity: 0.78;
  }

  .cmd-day-num,
  .cmd-weekday {
    cursor: pointer;
  }

  .power-ring-btn {
    position: relative;
    width: 54px;
    height: 54px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: transparent;
    border: none;
    padding: 0;
    cursor: pointer;
    border-radius: 50%;
  }
  .power-val.is-pomo {
    font-size: 10.5px;
  }
  .pomo-ctrls {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .pomo-btn {
    font-size: 9px;
    padding: 1px 6px;
    border-radius: 999px;
    border: 0.8px solid rgba(var(--accent-rgb), 0.34);
    background: rgba(var(--panel-rgb), 0.35);
    color: var(--ink);
    cursor: pointer;
  }
  .pomo-btn.is-on {
    background: var(--brand);
    border-color: var(--brand);
    color: var(--brand-ink);
  }
</style>

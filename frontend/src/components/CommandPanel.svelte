<script lang="ts">
  import { onDestroy, onMount, type Snippet } from 'svelte';
  import { engineScheduler } from '../lib/engineScheduler';
  import { THEMES, type ThemeKey } from '../lib/themes';
  import type { CommandPanelSettings } from '../lib/commandPanelSettings';

  interface Props {
    themeKey: ThemeKey;
    assistantName?: string;
    settings: CommandPanelSettings;
    settingsContent?: Snippet;
    onOpenSettings?: () => void;
  }

  let { themeKey, assistantName = 'JUNO', settings, settingsContent, onOpenSettings }: Props = $props();

  type HubTab = 'tasks' | 'calendar' | 'alarms';
  type HeroViewState = 'default' | 'calendar' | 'settings';

  interface CmdTask {
    id: string;
    text: string;
    done: boolean;
  }

  interface CmdEvent {
    id: string;
    dateKey: string; // YYYY-MM-DD
    time: string;
    title: string;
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

  const nowInit = new Date();
  const todayKey = toDateKey(nowInit);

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

  function loadData(): PersistedCmdData {
    if (typeof window === 'undefined') return defaultData();
    try {
      const raw = window.localStorage.getItem(DATA_STORAGE_KEY);
      if (!raw) return defaultData();
      const parsed = JSON.parse(raw) as Partial<PersistedCmdData>;
      return {
        tasks: Array.isArray(parsed.tasks) ? parsed.tasks : defaultData().tasks,
        events: Array.isArray(parsed.events) ? parsed.events : defaultData().events,
        alarms: Array.isArray(parsed.alarms) ? parsed.alarms : defaultData().alarms
      };
    } catch {
      return defaultData();
    }
  }

  const initData = loadData();

  // Interactive hub & hero state ('default' | 'calendar' | 'settings')
  let hubTab = $state<HubTab>('tasks');
  let heroView = $state<HeroViewState>('default');
  let paneDirection = $state<'open' | 'close'>('open');
  let paneAnimNonce = $state(0);

  // Quick status pills (top-right Hero glass pill)
  let wifiOn = $state(true);
  let volumeOn = $state(true);
  let bluetoothOn = $state(false);

  // Power ring state (defaults cleanly to 85%, updates from offline Battery API if present)
  let powerPct = $state(85);
  let powerCharging = $state(false);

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
  let newAlarmTime = $state('08:30');
  let newAlarmLabel = $state('');

  // Reaction & theme-flow states
  let recoilActive = $state(false);
  let datePulseActive = $state(false);
  let themeFlowActive = $state(false);
  let recoilTimer: ReturnType<typeof setTimeout> | null = null;
  let datePulseTimer: ReturnType<typeof setTimeout> | null = null;
  let themeFlowTimer: ReturnType<typeof setTimeout> | null = null;
  let lastThemeKey: ThemeKey | null = null;

  // Wave canvases & non-reactive RAF state
  let heroCanvasEl = $state<HTMLCanvasElement | null>(null);
  let powerCanvasEl = $state<HTMLCanvasElement | null>(null);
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
    if (!settings.tileReactions) return;
    recoilActive = false;
    if (recoilTimer) clearTimeout(recoilTimer);
    queueMicrotask(() => {
      recoilActive = true;
      recoilTimer = setTimeout(() => {
        recoilActive = false;
        recoilTimer = null;
      }, 480);
    });
  }

  function triggerDatePulse() {
    if (!settings.tileReactions) return;
    datePulseActive = false;
    if (datePulseTimer) clearTimeout(datePulseTimer);
    queueMicrotask(() => {
      datePulseActive = true;
      datePulseTimer = setTimeout(() => {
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
    }
    triggerRecoil();
  }

  function handleHubTabClick(next: HubTab) {
    if (next === 'calendar') {
      if (hubTab === 'calendar') {
        setHeroView(heroView === 'calendar' ? 'default' : 'calendar');
      } else {
        hubTab = 'calendar';
      }
      return;
    }
    hubTab = next;
    if (heroView === 'calendar') {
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

  function addTask() {
    const txt = newTaskText.trim();
    if (!txt) return;
    tasks = [...tasks, { id: `t_${Date.now()}`, text: txt, done: false }];
    newTaskText = '';
    persistData();
  }

  function toggleTask(id: string) {
    tasks = tasks.map((t) => (t.id === id ? { ...t, done: !t.done } : t));
    persistData();
  }

  function deleteTask(id: string) {
    tasks = tasks.filter((t) => t.id !== id);
    persistData();
  }

  function addEvent() {
    const ttl = newEventTitle.trim();
    if (!ttl) return;
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    events = [...events, { id: `e_${Date.now()}`, dateKey: selectedDateKey, time: `${hh}:${mm}`, title: ttl }];
    newEventTitle = '';
    persistData();
  }

  function deleteEvent(id: string) {
    events = events.filter((ev) => ev.id !== id);
    persistData();
  }

  function toggleAlarm(id: string) {
    alarms = alarms.map((a) => (a.id === id ? { ...a, on: !a.on } : a));
    persistData();
  }

  function addAlarm() {
    const t = (newAlarmTime || '08:00').trim();
    const lbl = newAlarmLabel.trim() || 'Reminder';
    alarms = [...alarms, { id: `a_${Date.now()}`, time: t, label: lbl, on: true }];
    newAlarmLabel = '';
    persistData();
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
      if (settings.liquidThemeFlow) {
        themeFlowActive = false;
        waveSurge = 1.0;
        if (themeFlowTimer) clearTimeout(themeFlowTimer);
        queueMicrotask(() => {
          themeFlowActive = true;
          drawWavesOnce();
          themeFlowTimer = setTimeout(() => {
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
    const layers = isPowerTile
      ? [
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
      for (let x = 0; x <= w + step; x += step) {
        const nx = x / w;
        const y =
          base +
          Math.sin(nx * Math.PI * 2 * l.freq + phase * l.speed + li * 1.4) * amp +
          Math.cos(nx * Math.PI * 1.3 - phase * 0.45 * l.speed) * (amp * 0.4);
        ctx.lineTo(x, y);
      }
      ctx.lineTo(w, h);
      ctx.closePath();
      ctx.globalAlpha = l.alpha;
      ctx.fillStyle = l.col;
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  function drawWavesOnce() {
    if (settings.panelStyle !== 'liquid_waves') return;
    drawWaveOnCanvas(heroCanvasEl, wavePhase, waveSurge, false);
    drawWaveOnCanvas(powerCanvasEl, wavePhase * 1.15 + 1.2, waveSurge, true);
  }

  function stopWaveLoop() {
    if (waveRafId !== null) {
      cancelAnimationFrame(waveRafId);
      waveRafId = null;
    }
  }

  function tickWaves() {
    waveRafId = null;
    if (wavePaused || settings.panelStyle !== 'liquid_waves') return;
    const shouldAnimate = settings.liveWaves || waveSurge > 0.01;
    if (!shouldAnimate) {
      drawWavesOnce();
      return;
    }
    wavePhase += 0.018 + waveSurge * 0.04;
    if (waveSurge > 0) {
      waveSurge = Math.max(0, waveSurge - 0.022);
    }
    drawWavesOnce();
    waveRafId = requestAnimationFrame(tickWaves);
  }

  function syncWaveLoop() {
    stopWaveLoop();
    if (wavePaused || settings.panelStyle !== 'liquid_waves') return;
    drawWavesOnce();
    if (settings.liveWaves || waveSurge > 0.01) {
      waveRafId = requestAnimationFrame(tickWaves);
    }
  }

  $effect(() => {
    void settings.panelStyle;
    void settings.liveWaves;
    void themeKey;
    void heroCanvasEl;
    void powerCanvasEl;
    queueMicrotask(() => syncWaveLoop());
  });

  onMount(() => {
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

    // Optional offline Web Battery API readout (falls back cleanly to 85%)
    const nav = navigator as Navigator & {
      getBattery?: () => Promise<{ level: number; charging: boolean; addEventListener?: (t: string, fn: () => void) => void }>;
    };
    if (typeof nav.getBattery === 'function') {
      void nav
        .getBattery()
        .then((bat) => {
          if (typeof bat?.level === 'number' && Number.isFinite(bat.level)) {
            powerPct = Math.max(1, Math.min(100, Math.round(bat.level * 100)));
            powerCharging = Boolean(bat.charging);
          }
        })
        .catch(() => {});
    }

    syncWaveLoop();
  });

  onDestroy(() => {
    stopWaveLoop();
    unregScheduler?.();
    if (recoilTimer) clearTimeout(recoilTimer);
    if (datePulseTimer) clearTimeout(datePulseTimer);
    if (themeFlowTimer) clearTimeout(themeFlowTimer);
  });

  const powerCircumference = 2 * Math.PI * 22;
  const powerDashOffset = $derived(powerCircumference * (1 - powerPct / 100));
</script>

<aside
  class="cmd-slab"
  class:is-empty-glass={settings.panelStyle === 'empty_glass'}
  class:is-recoil={recoilActive && settings.tileReactions}
  class:is-theme-flow={themeFlowActive && settings.liquidThemeFlow}
  class:no-reactions={!settings.tileReactions}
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
      class:tr-panes={settings.paneTransitions && settings.transitionStyle === 'panes'}
      class:tr-ease={settings.paneTransitions && settings.transitionStyle === 'ease'}
      class:tr-none={!settings.paneTransitions}
    >
      <!-- Pane A: Hero View -->
      <div class="hero-pane pane-main" aria-hidden={heroView !== 'default'}>
        <div class="hero-top-row">
          <div class="hero-brand">
            <span class="hero-brand-name font-juno-serif">{assistantName}</span>
            <span class="hero-theme-name">{activeTheme.name}</span>
          </div>

          <!-- Top-right translucent hairline glass pill: Wi-Fi, Volume, Bluetooth, Settings -->
          <div class="status-pill" role="group" aria-label="Quick system toggles">
            <button
              type="button"
              class="sp-toggle"
              class:is-on={wifiOn}
              onclick={() => (wifiOn = !wifiOn)}
              title={wifiOn ? 'Wi-Fi On' : 'Wi-Fi Off'}
              aria-label="Toggle Wi-Fi"
              aria-pressed={wifiOn}
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <path d="M2.8 7.6a10.4 10.4 0 0 1 14.4 0" />
                <path d="M5.6 10.6a6.4 6.4 0 0 1 8.8 0" />
                <path d="M8.5 13.6a2.4 2.4 0 0 1 3 0" />
                <circle cx="10" cy="16" r="0.8" fill="currentColor" stroke="none" />
              </svg>
            </button>
            <button
              type="button"
              class="sp-toggle"
              class:is-on={volumeOn}
              onclick={() => (volumeOn = !volumeOn)}
              title={volumeOn ? 'Volume On' : 'Volume Muted'}
              aria-label="Toggle Volume"
              aria-pressed={volumeOn}
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3.5 8h3l4-3.2v10.4l-4-3.2h-3z" />
                {#if volumeOn}
                  <path d="M13.5 7.4a3.8 3.8 0 0 1 0 5.2" />
                  <path d="M15.8 5.2a6.8 6.8 0 0 1 0 9.6" />
                {:else}
                  <path d="M13.8 8l3.2 4m0-4l-3.2 4" />
                {/if}
              </svg>
            </button>
            <button
              type="button"
              class="sp-toggle"
              class:is-on={bluetoothOn}
              onclick={() => (bluetoothOn = !bluetoothOn)}
              title={bluetoothOn ? 'Bluetooth On' : 'Bluetooth Off'}
              aria-label="Toggle Bluetooth"
              aria-pressed={bluetoothOn}
            >
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <path d="M6.5 6.5l7 7-3.5 3V3.5l3.5 3-7 7" />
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
          <div class="hero-hint-chip">
            <span class="dot-live"></span>
            <span>Offline · Quiet</span>
          </div>

          <!-- Bottom-right Weather Card -->
          <div class="weather-card">
            <div class="weather-top">
              <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="10" cy="10" r="3.4" />
                <path d="M10 3v1.6M10 15.4V17M3 10h1.6M15.4 10H17M5.1 5.1l1.1 1.1M13.8 13.8l1.1 1.1M14.9 5.1l-1.1 1.1M6.2 13.8l-1.1 1.1" />
              </svg>
              <strong class="weather-temp">24°</strong>
            </div>
            <span class="weather-desc">Clear · Calm</span>
          </div>
        </div>
      </div>

      <!-- Pane B: Interactive 7-Column Monthly Calendar -->
      <div class="hero-pane pane-calendar" aria-hidden={heroView !== 'calendar'}>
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
      <div class="hero-pane pane-settings" aria-hidden={heroView !== 'settings'}>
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
    </div>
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
          onclick={() => handleHubTabClick('tasks')}
        >
          Tasks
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
          Calendar
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={hubTab === 'alarms'}
          class="hub-tab"
          class:is-active={hubTab === 'alarms'}
          onclick={() => handleHubTabClick('alarms')}
        >
          Alarms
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
                  <span class="ev-time">{ev.time}</span>
                  <span class="hub-txt">{ev.title}</span>
                  <button type="button" class="hub-del" onclick={() => deleteEvent(ev.id)} aria-label="Delete event">×</button>
                </div>
              {/each}
            {/if}
          </div>
          <form
            class="hub-add"
            onsubmit={(e) => {
              e.preventDefault();
              addEvent();
            }}
          >
            <input
              type="text"
              class="hub-inp"
              bind:value={newEventTitle}
              placeholder="+ Event on {MONTHS_SHORT[selectedDate.getMonth()]} {selectedDayNum}…"
            />
          </form>

        {:else}
          <div class="hub-list">
            {#each alarms as a (a.id)}
              <div class="hub-row">
                <span class="ev-time">{a.time}</span>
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
        {/if}
      </div>
    </section>

    <!-- Bottom-Right (1fr): Split 1fr : 1.618fr vertically -->
    <div class="cmd-right-col">
      <!-- Top (1fr): Left (1fr) holds Day stacked over Weekday (1.618fr : 1fr); Right (1.618fr) holds Month Year -->
      <div class="cmd-date-cluster">
        <div class="cmd-day-stack">
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div
            class="cmd-tile cmd-day-num"
            class:is-date-pulse={datePulseActive && settings.tileReactions}
            style="--stagger-i: 2;"
            onpointermove={handleTilePointerMove}
          >
            {#if themeFlowActive && settings.liquidThemeFlow}
              <div class="liquid-wash" aria-hidden="true"></div>
            {/if}
            <span class="day-big font-juno-serif">{selectedDayNum}</span>
          </div>
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <div
            class="cmd-tile cmd-weekday"
            class:is-date-pulse={datePulseActive && settings.tileReactions}
            style="--stagger-i: 3;"
            onpointermove={handleTilePointerMove}
          >
            {#if themeFlowActive && settings.liquidThemeFlow}
              <div class="liquid-wash" aria-hidden="true"></div>
            {/if}
            <span class="weekday-lbl">{selectedWeekday}</span>
          </div>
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

      <!-- Bottom (1.618fr): Power (85%) circular ring over wave layer -->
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
          <div class="power-ring-wrap">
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
            <span class="power-val">{powerPct}%</span>
          </div>
          <span class="power-lbl">{powerCharging ? 'Charging' : 'Power'}</span>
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
  .hero-pane-stage.tr-none.view-settings .pane-settings {
    opacity: 1;
    pointer-events: auto;
  }

  /* Glass Panes vertical slide (0.48s ease-in-out) */
  .hero-pane-stage.tr-panes .hero-pane {
    transition:
      transform 0.48s ease-in-out,
      opacity 0.42s ease-in-out;
    will-change: transform, opacity;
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
  .hero-pane-stage.tr-panes.view-settings .pane-main {
    transform: translateY(-112%);
    opacity: 0;
    pointer-events: none;
  }
  .hero-pane-stage.tr-panes.view-calendar .pane-calendar,
  .hero-pane-stage.tr-panes.view-settings .pane-settings {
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

  /* Ease In-Out depth dissolve (0.44s ease-in-out) */
  .hero-pane-stage.tr-ease .hero-pane {
    transition:
      transform 0.44s ease-in-out,
      filter 0.44s ease-in-out,
      opacity 0.44s ease-in-out;
    will-change: transform, filter, opacity;
    transform: scale(0.95);
    filter: blur(6px);
    opacity: 0;
    pointer-events: none;
  }
  .hero-pane-stage.tr-ease.view-default .pane-main,
  .hero-pane-stage.tr-ease.view-calendar .pane-calendar,
  .hero-pane-stage.tr-ease.view-settings .pane-settings {
    transform: scale(1);
    filter: blur(0px);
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
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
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
    grid-template-columns: repeat(3, 1fr);
    border-bottom: 0.8px solid rgba(var(--accent-rgb), 0.2);
    position: relative;
    z-index: 2;
  }
  .hub-tab {
    padding: 7px 4px;
    font-size: 10.5px;
    font-weight: 500;
    letter-spacing: 0.03em;
    color: var(--muted);
    border-right: 0.8px solid rgba(var(--accent-rgb), 0.16);
    transition: background-color 0.2s ease, color 0.2s ease;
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
</style>

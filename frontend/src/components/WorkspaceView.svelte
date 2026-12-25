<script lang="ts">
  import { onMount } from 'svelte';
  import LedgerStudioView from './LedgerStudioView.svelte';
  import {
    createReminder,
    createTask,
    createWorkflowNode,
    createWorkspace,
    deleteReminder,
    deleteTask,
    getWorkflow,
    listReminders,
    listTasks,
    listWorkspaces,
    streamChat,
    updateReminder,
    updateTask,
    updateWorkflowNode,
    type ReminderItem,
    type TaskItem,
    type WorkflowEdge,
    type WorkflowNode
  } from '../lib/bridge';
  import { THEMES, type ThemeKey } from '../lib/themes';

  interface Props {
    themeKey: ThemeKey;
    refreshSignal: number;
    onNotify: (msg: string, undoId?: number) => void;
  }

  let { themeKey, refreshSignal, onNotify }: Props = $props();

  type WsTab = 'gantt' | 'tasks' | 'reminders' | 'calendar' | 'workflow' | 'accounting';
  let activeTab = $state<WsTab>('gantt');

  // Multi-workspace
  let workspaces = $state<Array<{ id: number; name: string; color: string; is_default: number }>>([]);
  let activeWorkspaceId = $state(1);
  let addingSpace = $state(false);
  let newSpaceName = $state('');

  // Data
  let tasks = $state<TaskItem[]>([]);
  let reminders = $state<ReminderItem[]>([]);
  let nodes = $state<WorkflowNode[]>([]);
  let edges = $state<WorkflowEdge[]>([]);
  let localLedgerRefresh = $state(0);

  // Gantt controls
  let ganttZoom = $state<7 | 14 | 30>(14);
  let ganttOffsetDays = $state(-2);
  let selectedTaskId = $state<number | null>(null);

  // Forms
  let newTaskTitle = $state('');
  let newTaskDate = $state(todayIso());
  let newTaskDays = $state(3);

  let newRemTitle = $state('');
  let newRemDue = $state(`${todayIso()}T20:00`);

  let newNodeTitle = $state('');

  // Calendar state
  let calYear = $state(new Date().getFullYear());
  let calMonth = $state(new Date().getMonth());
  let selectedCalIso = $state(todayIso());

  // Floating Ask Juno helper
  let askInput = $state('');
  let askBusy = $state(false);
  let askReply = $state('');

  // Workflow drag state
  let draggingNodeId = $state<number | null>(null);
  let dragOffset = { x: 0, y: 0 };
  let wfCanvasEl = $state<HTMLDivElement | null>(null);

  function todayIso(): string {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  function addDaysIso(baseIso: string, delta: number): string {
    const d = new Date(`${baseIso}T00:00:00`);
    d.setDate(d.getDate() + delta);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  function diffDays(aIso: string, bIso: string): number {
    const a = new Date(`${aIso}T00:00:00`).getTime();
    const b = new Date(`${bIso}T00:00:00`).getTime();
    return Math.round((b - a) / 86400000);
  }

  const ganttStartIso = $derived(addDaysIso(todayIso(), ganttOffsetDays));
  const ganttDays = $derived.by(() => {
    const today = todayIso();
    return Array.from({ length: ganttZoom }, (_, i) => {
      const iso = addDaysIso(ganttStartIso, i);
      const dt = new Date(`${iso}T00:00:00`);
      return {
        iso,
        dow: dt.toLocaleDateString(undefined, { weekday: 'short' }),
        dayNum: dt.getDate(),
        monthShort: dt.toLocaleDateString(undefined, { month: 'short' }),
        isToday: iso === today
      };
    });
  });

  const todayColIdx = $derived(ganttDays.findIndex((d) => d.isToday));
  const themeColors = $derived((THEMES[themeKey] ?? THEMES.paul).colors);
  const selectedTask = $derived(tasks.find((t) => t.id === selectedTaskId) ?? tasks[0] ?? null);

  async function loadAll() {
    try {
      const [wsRes, tRes, rRes, wfRes] = await Promise.all([
        listWorkspaces(),
        listTasks(activeWorkspaceId, true),
        listReminders(activeWorkspaceId, true),
        getWorkflow(activeWorkspaceId)
      ]);
      workspaces = wsRes.workspaces;
      tasks = tRes.tasks;
      reminders = rRes.reminders;
      nodes = wfRes.nodes;
      edges = wfRes.edges;
      if (selectedTaskId === null && tasks.length > 0) {
        selectedTaskId = tasks[0].id;
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load workspace data.');
    }
  }

  async function handleCreateSpace() {
    const name = newSpaceName.trim();
    if (!name) return;
    try {
      const res = await createWorkspace(name);
      newSpaceName = '';
      addingSpace = false;
      activeWorkspaceId = res.workspace.id;
      await loadAll();
      onNotify(`Created workspace "${res.workspace.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create workspace.');
    }
  }

  async function handleAddTask() {
    const title = newTaskTitle.trim();
    if (!title) return;
    try {
      const res = await createTask({
        title,
        start_date: newTaskDate,
        days: Math.max(1, Number(newTaskDays) || 1),
        workspace_id: activeWorkspaceId
      });
      newTaskTitle = '';
      selectedTaskId = res.task.id;
      await loadAll();
      onNotify(`Added task #${res.task.id}: ${res.task.title}`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not add task.');
    }
  }

  async function handleToggleTask(t: TaskItem) {
    try {
      const res = await updateTask(t.id, { done: t.done ? 0 : 1 });
      await loadAll();
      onNotify(`Updated task #${t.id}`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not update task.');
    }
  }

  async function handleShiftTask(t: TaskItem, dayDelta: number, durationDelta = 0) {
    try {
      const nextStart = addDaysIso(t.start_date, dayDelta);
      const nextDays = Math.max(1, t.days + durationDelta);
      const res = await updateTask(t.id, { start_date: nextStart, days: nextDays });
      await loadAll();
      onNotify(`Updated #${t.id} (${nextStart}, ${nextDays}d)`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not reschedule task.');
    }
  }

  async function handleDeleteTask(t: TaskItem) {
    try {
      const res = await deleteTask(t.id);
      if (selectedTaskId === t.id) selectedTaskId = null;
      await loadAll();
      onNotify(`Deleted task #${t.id}`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete task.');
    }
  }

  function applyQuickReminderTime(preset: '1h' | 'tonight' | 'tomorrow') {
    const now = new Date();
    if (preset === '1h') {
      now.setHours(now.getHours() + 1);
    } else if (preset === 'tonight') {
      now.setHours(20, 0, 0, 0);
    } else {
      now.setDate(now.getDate() + 1);
      now.setHours(9, 0, 0, 0);
    }
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, '0');
    const d = String(now.getDate()).padStart(2, '0');
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    newRemDue = `${y}-${m}-${d}T${hh}:${mm}`;
  }

  async function handleAddReminder() {
    const title = newRemTitle.trim();
    if (!title || !newRemDue) return;
    try {
      const res = await createReminder({ title, due_at: newRemDue, workspace_id: activeWorkspaceId });
      newRemTitle = '';
      await loadAll();
      onNotify(`Reminder #${res.reminder.id} scheduled.`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not add reminder.');
    }
  }

  async function handleToggleReminder(r: ReminderItem) {
    try {
      const res = await updateReminder(r.id, { done: !r.done });
      await loadAll();
      onNotify(`Updated reminder #${r.id}`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not update reminder.');
    }
  }

  async function handleDeleteReminder(r: ReminderItem) {
    try {
      const res = await deleteReminder(r.id);
      await loadAll();
      onNotify(`Removed reminder #${r.id}`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete reminder.');
    }
  }

  async function handleAddNode() {
    const title = newNodeTitle.trim();
    if (!title) return;
    try {
      const offset = nodes.length * 36;
      const res = await createWorkflowNode({
        title,
        x: 60 + (offset % 420),
        y: 70 + ((offset * 2) % 220),
        workspace_id: activeWorkspaceId
      });
      newNodeTitle = '';
      await loadAll();
      onNotify(`Added workflow node #${res.node.id}`, res.undo_id);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not add workflow node.');
    }
  }

  function startDragNode(e: PointerEvent, node: WorkflowNode) {
    draggingNodeId = node.id;
    const rect = wfCanvasEl?.getBoundingClientRect();
    if (rect) {
      dragOffset = {
        x: e.clientX - rect.left - node.x,
        y: e.clientY - rect.top - node.y
      };
    }
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  }

  function moveDragNode(e: PointerEvent) {
    if (draggingNodeId === null || !wfCanvasEl) return;
    const rect = wfCanvasEl.getBoundingClientRect();
    const nx = Math.max(12, Math.min(rect.width - 170, e.clientX - rect.left - dragOffset.x));
    const ny = Math.max(12, Math.min(rect.height - 60, e.clientY - rect.top - dragOffset.y));
    nodes = nodes.map((n) => (n.id === draggingNodeId ? { ...n, x: nx, y: ny } : n));
  }

  async function endDragNode() {
    if (draggingNodeId === null) return;
    const target = nodes.find((n) => n.id === draggingNodeId);
    draggingNodeId = null;
    if (target) {
      try {
        await updateWorkflowNode(target.id, { x: target.x, y: target.y });
      } catch (err) {
        onNotify(err instanceof Error ? err.message : 'Could not save node position.');
      }
    }
  }

  async function handleAskJuno() {
    const q = askInput.trim();
    if (!q || askBusy) return;
    askInput = '';
    askBusy = true;
    askReply = '';
    let acc = '';
    try {
      await streamChat(
        { message: q, session_id: `workspace-${activeWorkspaceId}`, mode: 'workspace' },
        {
          onToken(delta) {
            acc += delta;
            askReply = acc;
          },
          onDone(done) {
            askReply = done.content || acc || 'Done.';
            if (done.undo_ids?.length) {
              onNotify(`Juno updated workspace.`, done.undo_ids[done.undo_ids.length - 1]);
            }
            localLedgerRefresh += 1;
            void loadAll();
          },
          onError(msg) {
            askReply = `Ollama unavailable (${msg}).`;
          }
        }
      );
    } catch (err) {
      askReply = `Ollama unavailable (${err instanceof Error ? err.message : 'stream error'}).`;
    } finally {
      askBusy = false;
    }
  }

  // Calendar grid helper
  const calendarCells = $derived.by(() => {
    const first = new Date(calYear, calMonth, 1);
    const startDow = first.getDay();
    const daysInMonth = new Date(calYear, calMonth + 1, 0).getDate();
    const cells: Array<{ iso: string | null; day: number | null }> = [];
    for (let i = 0; i < startDow; i++) cells.push({ iso: null, day: null });
    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${calYear}-${String(calMonth + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      cells.push({ iso, day: d });
    }
    return cells;
  });

  function taskBarStyle(t: TaskItem, idx: number): { left: number; width: number; visible: boolean; color: string } {
    const offset = diffDays(ganttStartIso, t.start_date);
    const end = offset + t.days;
    if (end <= 0 || offset >= ganttZoom) {
      return { left: 0, width: 0, visible: false, color: themeColors[idx % themeColors.length] };
    }
    const clampedStart = Math.max(0, offset);
    const clampedEnd = Math.min(ganttZoom, end);
    return {
      left: (clampedStart / ganttZoom) * 100,
      width: Math.max(((clampedEnd - clampedStart) / ganttZoom) * 100, 4),
      visible: true,
      color: t.color || themeColors[idx % themeColors.length]
    };
  }

  function reminderLeftPct(r: ReminderItem): number | null {
    const datePart = r.due_at.slice(0, 10);
    const offset = diffDays(ganttStartIso, datePart);
    if (offset < 0 || offset >= ganttZoom) return null;
    return ((offset + 0.5) / ganttZoom) * 100;
  }

  function edgePath(edge: WorkflowEdge): string {
    const src = nodes.find((n) => n.id === edge.source_id);
    const dst = nodes.find((n) => n.id === edge.target_id);
    if (!src || !dst) return '';
    const x1 = src.x + 150;
    const y1 = src.y + 24;
    const x2 = dst.x;
    const y2 = dst.y + 24;
    const mx = (x1 + x2) / 2;
    return `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`;
  }

  $effect(() => {
    void refreshSignal;
    void activeWorkspaceId;
    void loadAll();
  });
</script>

<section class="ws-page">
  <!-- Unified Workspace Header: Multi-Space Switcher + 6 Tabs -->
  <div class="aerogel-rain ws-header">
    <div class="ws-spaces">
      <select
        class="space-select inner-fill"
        bind:value={activeWorkspaceId}
        aria-label="Active workspace"
      >
        {#each workspaces as ws (ws.id)}
          <option value={ws.id}>{ws.name}</option>
        {/each}
      </select>

      {#if addingSpace}
        <form
          class="space-form"
          onsubmit={(e) => {
            e.preventDefault();
            void handleCreateSpace();
          }}
        >
          <input
            type="text"
            bind:value={newSpaceName}
            placeholder="New space..."
            class="mini-input inner-fill"
          />
          <button type="submit" class="mini-btn accent">Add</button>
          <button type="button" class="mini-btn" onclick={() => (addingSpace = false)}>×</button>
        </form>
      {:else}
        <button type="button" class="mini-btn inner-fill" onclick={() => (addingSpace = true)}>
          + Space
        </button>
      {/if}
    </div>

    <div class="ws-tabs" role="tablist">
      {#each (['gantt', 'tasks', 'reminders', 'calendar', 'workflow', 'accounting'] as WsTab[]) as tab}
        <button
          type="button"
          class="nav-pill-btn ws-tab"
          class:active={activeTab === tab}
          onclick={() => (activeTab = tab)}
        >
          {tab === 'gantt'
            ? 'Gantt'
            : tab === 'tasks'
              ? 'Tasks'
              : tab === 'reminders'
                ? 'Reminders'
                : tab === 'calendar'
                  ? 'Calendar'
                  : tab === 'workflow'
                    ? 'Workflow'
                    : 'Accounting'}
        </button>
      {/each}
    </div>
  </div>

  <!-- TAB 1: FULL-WIDTH SPACIOUS ZOOMABLE GANTT CHART -->
  {#if activeTab === 'gantt'}
    <div class="aerogel-rain ws-card">
      <div class="card-head hairline-b">
        <div>
          <h2 class="card-title font-juno-serif">Timeline &amp; Gantt</h2>
          <p class="card-sub">Generous lanes · theme-matched glossy bars · dedicated Reminders row</p>
        </div>

        <div class="gantt-toolbar">
          <div class="pill-group inner-fill">
            <button type="button" class="nav-pill-btn zoom-btn" class:active={ganttZoom === 7} onclick={() => (ganttZoom = 7)}>Week</button>
            <button type="button" class="nav-pill-btn zoom-btn" class:active={ganttZoom === 14} onclick={() => (ganttZoom = 14)}>2 Weeks</button>
            <button type="button" class="nav-pill-btn zoom-btn" class:active={ganttZoom === 30} onclick={() => (ganttZoom = 30)}>Month</button>
          </div>
          <div class="pill-group inner-fill">
            <button type="button" class="zoom-btn" onclick={() => (ganttOffsetDays -= 4)}>←</button>
            <button type="button" class="zoom-btn" onclick={() => (ganttOffsetDays = -2)}>Today</button>
            <button type="button" class="zoom-btn" onclick={() => (ganttOffsetDays += 4)}>→</button>
          </div>
        </div>
      </div>

      <!-- Quick add task inline above Gantt -->
      <form
        class="inline-form"
        onsubmit={(e) => {
          e.preventDefault();
          void handleAddTask();
        }}
      >
        <input type="text" bind:value={newTaskTitle} placeholder="Add a timeline task..." class="field-input inner-fill grow" />
        <input type="date" bind:value={newTaskDate} class="field-input inner-fill" />
        <input type="number" min="1" max="60" bind:value={newTaskDays} class="field-input inner-fill days-in" title="Days" />
        <button type="submit" class="orange-pop-cta add-btn">+ Add Task</button>
      </form>

      <div class="tl-grid" style="--cols: {ganttZoom};">
        <!-- Day Header Row -->
        <div class="tl-row tl-head">
          <div class="tl-lab">Tasks ({tasks.length})</div>
          <div class="tl-track tl-cols">
            {#each ganttDays as d (d.iso)}
              <div class="tl-col" class:today={d.isToday}>
                <span>{ganttZoom <= 14 ? d.dow : d.monthShort}</span>
                <b>{d.dayNum}</b>
              </div>
            {/each}
          </div>
        </div>

        <!-- Dedicated Reminders Lane -->
        <div class="tl-row tl-remrow">
          <div class="tl-lab">Reminders</div>
          <div class="tl-track">
            {#if todayColIdx >= 0}
              <div class="tl-now" style="left: {((todayColIdx + 0.5) / ganttZoom) * 100}%;"></div>
            {/if}
            {#each reminders as r (r.id)}
              {@const pos = reminderLeftPct(r)}
              {#if pos !== null}
                <button
                  type="button"
                  class="tl-rem-pill"
                  style="left: {pos}%;"
                  title="{r.title} ({r.due_at})"
                  onclick={() => handleToggleReminder(r)}
                >
                  <span>{r.done ? '✓' : '•'}</span>
                  <span>{r.title}</span>
                </button>
              {/if}
            {/each}
          </div>
        </div>

        <!-- Task Lanes -->
        {#if tasks.length === 0}
          <div class="empty-lane">No tasks in this workspace yet — add one above to populate the Gantt chart.</div>
        {:else}
          {#each tasks as t, i (t.id)}
            {@const bar = taskBarStyle(t, i)}
            <div class="tl-row">
              <button
                type="button"
                class="tl-lab"
                onclick={() => (selectedTaskId = t.id)}
                title="#{t.id} {t.title}"
              >
                #{t.id} {t.title}
              </button>
              <div class="tl-track">
                {#if todayColIdx >= 0}
                  <div class="tl-now" style="left: {((todayColIdx + 0.5) / ganttZoom) * 100}%;"></div>
                {/if}
                {#if bar.visible}
                  <button
                    type="button"
                    class="tl-task"
                    class:done={Boolean(t.done)}
                    class:sel={selectedTask?.id === t.id}
                    style="left: {bar.left}%; width: {bar.width}%; --bar-c: {bar.color};"
                    onclick={() => (selectedTaskId = t.id)}
                  >
                    {t.title} ({t.days}d)
                  </button>
                {/if}
              </div>
            </div>
          {/each}
        {/if}
      </div>

      <!-- Live Bottom Bar Inspector -->
      {#if selectedTask}
        <div class="inspector inner-fill">
          <div class="insp-info">
            <span class="insp-badge">#{selectedTask.id}</span>
            <strong>{selectedTask.title}</strong>
            <span class="insp-meta">{selectedTask.start_date} · {selectedTask.days} day(s) · {selectedTask.done ? 'Done' : 'Open'}</span>
          </div>
          <div class="insp-actions">
            <button type="button" class="mini-btn inner-fill" onclick={() => handleShiftTask(selectedTask, -1, 0)}>← Start</button>
            <button type="button" class="mini-btn inner-fill" onclick={() => handleShiftTask(selectedTask, 1, 0)}>Start →</button>
            <button type="button" class="mini-btn inner-fill" onclick={() => handleShiftTask(selectedTask, 0, -1)}>-1d</button>
            <button type="button" class="mini-btn inner-fill" onclick={() => handleShiftTask(selectedTask, 0, 1)}>+1d</button>
            <button type="button" class="mini-btn accent" onclick={() => handleToggleTask(selectedTask)}>
              {selectedTask.done ? 'Reopen' : 'Mark Done'}
            </button>
            <button type="button" class="mini-btn danger" onclick={() => handleDeleteTask(selectedTask)}>Delete</button>
          </div>
        </div>
      {/if}
    </div>

  <!-- TAB 2: TASKS -->
  {:else if activeTab === 'tasks'}
    <div class="aerogel-rain ws-card">
      <div class="card-head hairline-b">
        <h2 class="card-title font-juno-serif">Tasks</h2>
      </div>
      <form
        class="inline-form"
        onsubmit={(e) => {
          e.preventDefault();
          void handleAddTask();
        }}
      >
        <input type="text" bind:value={newTaskTitle} placeholder="New task title..." class="field-input inner-fill grow" />
        <input type="date" bind:value={newTaskDate} class="field-input inner-fill" />
        <input type="number" min="1" max="60" bind:value={newTaskDays} class="field-input inner-fill days-in" />
        <button type="submit" class="orange-pop-cta add-btn">Add Task</button>
      </form>
      <div class="list-stack">
        {#each tasks as t (t.id)}
          <div class="list-row inner-fill">
            <label class="row-check">
              <input type="checkbox" checked={Boolean(t.done)} onchange={() => handleToggleTask(t)} />
              <span class:strike={Boolean(t.done)}><strong>#{t.id}</strong> {t.title}</span>
            </label>
            <div class="row-meta">
              <span>{t.start_date} · {t.days}d</span>
              <button type="button" class="mini-btn danger" onclick={() => handleDeleteTask(t)}>Delete</button>
            </div>
          </div>
        {:else}
          <p class="muted-note">No tasks yet.</p>
        {/each}
      </div>
    </div>

  <!-- TAB 3: REMINDERS WITH QUICK-TIME CHIPS -->
  {:else if activeTab === 'reminders'}
    <div class="aerogel-rain ws-card">
      <div class="card-head hairline-b">
        <div>
          <h2 class="card-title font-juno-serif">Reminders</h2>
          <p class="card-sub">Quick-time chips · also plotted on the Gantt Reminders lane</p>
        </div>
        <div class="chip-row">
          <button type="button" class="mini-btn inner-fill" onclick={() => applyQuickReminderTime('1h')}>+1 hour</button>
          <button type="button" class="mini-btn inner-fill" onclick={() => applyQuickReminderTime('tonight')}>Tonight 8 PM</button>
          <button type="button" class="mini-btn inner-fill" onclick={() => applyQuickReminderTime('tomorrow')}>Tomorrow 9 AM</button>
        </div>
      </div>

      <form
        class="inline-form"
        onsubmit={(e) => {
          e.preventDefault();
          void handleAddReminder();
        }}
      >
        <input type="text" bind:value={newRemTitle} placeholder="Remind me to..." class="field-input inner-fill grow" />
        <input type="datetime-local" bind:value={newRemDue} class="field-input inner-fill" />
        <button type="submit" class="orange-pop-cta add-btn">Set Reminder</button>
      </form>

      <div class="list-stack">
        {#each reminders as r (r.id)}
          <div class="list-row inner-fill">
            <label class="row-check">
              <input type="checkbox" checked={Boolean(r.done)} onchange={() => handleToggleReminder(r)} />
              <span class:strike={Boolean(r.done)}><strong>#{r.id}</strong> {r.title}</span>
            </label>
            <div class="row-meta">
              <span>{r.due_at.replace('T', ' ')}</span>
              <button type="button" class="mini-btn danger" onclick={() => handleDeleteReminder(r)}>Delete</button>
            </div>
          </div>
        {:else}
          <p class="muted-note">No reminders scheduled yet.</p>
        {/each}
      </div>
    </div>

  <!-- TAB 4: CALENDAR -->
  {:else if activeTab === 'calendar'}
    <div class="aerogel-rain ws-card">
      <div class="card-head hairline-b">
        <h2 class="card-title font-juno-serif">
          {new Date(calYear, calMonth, 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}
        </h2>
        <div class="pill-group inner-fill">
          <button
            type="button"
            class="zoom-btn"
            onclick={() => {
              if (calMonth === 0) {
                calMonth = 11;
                calYear -= 1;
              } else {
                calMonth -= 1;
              }
            }}
          >
            ←
          </button>
          <button
            type="button"
            class="zoom-btn"
            onclick={() => {
              const now = new Date();
              calYear = now.getFullYear();
              calMonth = now.getMonth();
              selectedCalIso = todayIso();
            }}
          >
            Today
          </button>
          <button
            type="button"
            class="zoom-btn"
            onclick={() => {
              if (calMonth === 11) {
                calMonth = 0;
                calYear += 1;
              } else {
                calMonth += 1;
              }
            }}
          >
            →
          </button>
        </div>
      </div>

      <div class="cal-grid">
        {#each ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] as dow}
          <div class="cal-dow">{dow}</div>
        {/each}
        {#each calendarCells as cell, idx (idx)}
          {#if cell.iso}
            {@const dayTasks = tasks.filter((t) => cell.iso! >= t.start_date && cell.iso! < addDaysIso(t.start_date, t.days))}
            {@const dayRems = reminders.filter((r) => r.due_at.startsWith(cell.iso!))}
            <button
              type="button"
              class="cal-cell inner-fill"
              class:today={cell.iso === todayIso()}
              class:selected={cell.iso === selectedCalIso}
              onclick={() => (selectedCalIso = cell.iso!)}
            >
              <span class="cal-num">{cell.day}</span>
              <div class="cal-dots">
                {#each dayTasks.slice(0, 3) as _}
                  <span class="dot task-dot"></span>
                {/each}
                {#each dayRems.slice(0, 2) as _}
                  <span class="dot rem-dot"></span>
                {/each}
              </div>
            </button>
          {:else}
            <div class="cal-empty"></div>
          {/if}
        {/each}
      </div>

      <div class="inspector inner-fill">
        <strong>{selectedCalIso}</strong>
        <span class="insp-meta">
          {tasks.filter((t) => selectedCalIso >= t.start_date && selectedCalIso < addDaysIso(t.start_date, t.days)).length} task(s) ·
          {reminders.filter((r) => r.due_at.startsWith(selectedCalIso)).length} reminder(s)
        </span>
      </div>
    </div>

  <!-- TAB 5: BOBBING WORKFLOW NODES -->
  {:else if activeTab === 'workflow'}
    <div class="aerogel-rain ws-card">
      <div class="card-head hairline-b">
        <div>
          <h2 class="card-title font-juno-serif">Workflow Canvas</h2>
          <p class="card-sub">Drag bobbing nodes freely — positions persist to SQLite</p>
        </div>
        <form
          class="space-form"
          onsubmit={(e) => {
            e.preventDefault();
            void handleAddNode();
          }}
        >
          <input type="text" bind:value={newNodeTitle} placeholder="New workflow node..." class="mini-input inner-fill" />
          <button type="submit" class="orange-pop-cta mini-cta">+ Node</button>
        </form>
      </div>

      <div
        class="wf-canvas inner-fill"
        role="application"
        aria-label="Workflow canvas"
        bind:this={wfCanvasEl}
        onpointermove={moveDragNode}
        onpointerup={endDragNode}
        onpointercancel={endDragNode}
      >
        <svg class="wf-svg" aria-hidden="true">
          {#each edges as edge (edge.id)}
            <path d={edgePath(edge)} fill="none" stroke="rgba(var(--accent-rgb), 0.45)" stroke-width="2" />
          {/each}
        </svg>

        {#each nodes as node (node.id)}
          <div
            class="wf-node wf-pill inner-fill"
            class:dragging={draggingNodeId === node.id}
            style="left: {node.x}px; top: {node.y}px;"
            onpointerdown={(e) => startDragNode(e, node)}
            role="button"
            tabindex="0"
          >
            <span class="wf-dot"></span>
            <span>#{node.id} {node.title}</span>
          </div>
        {:else}
          <div class="empty-lane">Add workflow nodes above to map your steps visually.</div>
        {/each}
      </div>
    </div>

  <!-- TAB 6: PHASE 8 DOUBLE-ENTRY LEDGER STUDIO -->
  {:else}
    <LedgerStudioView
      workspaceId={activeWorkspaceId}
      refreshSignal={refreshSignal + localLedgerRefresh}
      {onNotify}
    />
  {/if}

  <!-- Floating Ask Juno Workspace Helper -->
  <div class="aerogel-rain ask-bar">
    <form
      class="ask-form"
      onsubmit={(e) => {
        e.preventDefault();
        void handleAskJuno();
      }}
    >
      <span class="ask-label font-juno-serif">Ask Juno</span>
      <input
        type="text"
        bind:value={askInput}
        placeholder="e.g. Add a task for Friday, remind me at 8 PM, or log expense 250 for coffee..."
        class="ask-input inner-fill"
        disabled={askBusy}
      />
      <button type="submit" class="orange-pop-cta ask-btn" disabled={askBusy || !askInput.trim()}>
        {askBusy ? '…' : 'Run'}
      </button>
    </form>
    {#if askReply}
      <p class="ask-reply">{askReply}</p>
    {/if}
  </div>
</section>

<style>
  .ws-page {
    max-width: 1180px;
    margin: 0 auto;
    padding: 20px 24px 54px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .ws-header {
    border-radius: 18px;
    padding: 10px 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .ws-spaces {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .space-select {
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 12px;
    outline: none;
  }
  .space-form {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .ws-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .ws-tab {
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 500;
  }
  .ws-card {
    border-radius: 22px;
    padding: 20px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .card-head {
    padding-bottom: 12px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .card-title {
    margin: 0;
    font-size: 18px;
    font-weight: 400;
    letter-spacing: 0.04em;
  }
  .card-sub {
    margin: 2px 0 0;
    font-size: 12px;
    color: var(--muted);
  }
  .gantt-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .pill-group {
    display: inline-flex;
    padding: 2px;
    border-radius: 999px;
    gap: 2px;
  }
  .zoom-btn {
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .zoom-btn:hover {
    color: var(--ink);
  }
  .inline-form {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .field-input {
    padding: 8px 12px;
    border-radius: 12px;
    font-size: 13px;
    outline: none;
  }
  .field-input:focus {
    border-color: var(--accent);
  }
  .grow {
    flex: 1;
    min-width: 180px;
  }
  .days-in {
    width: 72px;
  }
  .add-btn {
    padding: 8px 16px;
    font-size: 12px;
  }
  .inspector {
    padding: 12px 14px;
    border-radius: 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    font-size: 12.5px;
  }
  .insp-info {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .insp-badge {
    padding: 2px 8px;
    border-radius: 999px;
    background: var(--brand);
    color: var(--brand-ink);
    font-size: 11px;
  }
  .insp-meta {
    color: var(--muted);
    font-size: 12px;
  }
  .insp-actions,
  .chip-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .mini-input {
    padding: 5px 10px;
    border-radius: 999px;
    font-size: 12px;
    outline: none;
  }
  .mini-btn {
    padding: 5px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .mini-btn.accent {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .mini-btn.danger {
    color: var(--warn);
  }
  .mini-cta {
    padding: 6px 12px;
    font-size: 11.5px;
  }
  .list-stack {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .list-row {
    padding: 10px 14px;
    border-radius: 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    font-size: 13px;
  }
  .row-check {
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
  }
  .row-meta {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 12px;
    color: var(--muted);
  }
  .strike {
    text-decoration: line-through;
    opacity: 0.6;
  }
  .empty-lane {
    padding: 28px 18px;
    text-align: center;
    font-size: 13px;
    color: var(--muted);
  }
  .muted-note {
    margin: 4px 0;
    font-size: 13px;
    color: var(--muted);
  }
  .cal-grid {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 6px;
  }
  .cal-dow {
    text-align: center;
    font-size: 11px;
    color: var(--muted);
    padding: 4px 0;
  }
  .cal-cell {
    min-height: 68px;
    padding: 8px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: flex-start;
  }
  .cal-cell.today {
    border-color: var(--pop-orange);
  }
  .cal-cell.selected {
    background: rgba(var(--brand-rgb), 0.28);
  }
  .cal-num {
    font-size: 12.5px;
    font-weight: 600;
  }
  .cal-dots {
    display: flex;
    gap: 4px;
  }
  .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
  }
  .task-dot {
    background: var(--brand);
  }
  .rem-dot {
    background: var(--pop-orange);
  }
  .wf-canvas {
    position: relative;
    height: 360px;
    border-radius: 16px;
    overflow: hidden;
  }
  .wf-svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }
  .wf-pill {
    padding: 10px 14px;
    border-radius: 14px;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 12.5px;
    min-width: 150px;
    background: rgba(var(--panel-rgb), 0.78);
  }
  .wf-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent);
  }
  .ask-bar {
    border-radius: 18px;
    padding: 12px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .ask-form {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .ask-label {
    font-size: 12px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--accent);
    white-space: nowrap;
  }
  .ask-input {
    flex: 1;
    padding: 8px 12px;
    border-radius: 999px;
    font-size: 13px;
    outline: none;
  }
  .ask-btn {
    padding: 8px 16px;
    font-size: 12px;
  }
  .ask-reply {
    margin: 0;
    font-size: 12.5px;
    color: var(--muted);
    padding-left: 4px;
  }
</style>

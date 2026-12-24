import { apiFetch } from './http';

export type RuntimeMode = 'desktop' | 'web';

export interface WindowState {
  mode: RuntimeMode;
  frameless: boolean;
  maximized: boolean;
  tray_active?: boolean;
  close_to_tray?: boolean;
  title: string;
}

export type VoiceDevicePreference = 'auto' | 'cuda' | 'cpu';

export interface VoiceStatus {
  available: boolean;
  backend: string;
  device: string;
  active_device?: string;
  cuda_available?: boolean;
  device_preference?: VoiceDevicePreference;
  model_warm?: boolean;
  idle_unload_seconds?: number;
  compute_type: string;
  vram_mb: number | null;
  model_size: string;
  model_cached: boolean;
  model_dir: string;
  local_model_path: string | null;
  unload_after: boolean;
}

export interface VoiceTranscriptionResult {
  text: string;
  language: string;
  duration_ms: number;
  device: string;
  compute_type: string;
  model_size: string;
}

export interface TTSLocalModel {
  id: string;
  name: string;
  kind: 'piper' | 'kokoro';
  has_config: boolean;
  size_mb: number;
}

export interface TTSStatus {
  offline: boolean;
  vram_mb: number | null;
  device: string;
  active_device?: string;
  cuda_available?: boolean;
  device_preference?: VoiceDevicePreference;
  model_warm?: boolean;
  idle_unload_seconds?: number;
  onnx_runtime: string | null;
  onnx_ready: boolean;
  active_engine: string;
  model_dir: string;
  models: TTSLocalModel[];
  hint: string;
}

export interface TTSClause {
  text: string;
  pause_ms: number;
  rate_scale: number;
  pitch_hint: string;
  est_duration_ms: number;
}

export interface TTSSynthesizeResponse {
  engine: string;
  voice: string;
  rate: number;
  normalized_text: string;
  clauses: TTSClause[];
  audio_base64: string | null;
  mime_type: string | null;
  total_est_duration_ms: number;
  used_ai: boolean;
}

export interface ReminderNotificationEvent {
  id: number;
  title: string;
  due_at: string;
  fired_at: string;
}

export interface HealthInfo {
  name: string;
  version: string;
  phase: string;
  offline: boolean;
  runtime_stack: string;
  mode: RuntimeMode;
  db_pragmas: {
    journal_mode: string;
    synchronous: number;
    mmap_size: number;
    foreign_keys: number;
  };
  ollama_url: string;
}

export interface SystemFontsResponse {
  fonts: string[];
  count: number;
  platform: string;
  used_ai: boolean;
}

export const STARTER_FONTS: string[] = [
  'Arial',
  'Calibri',
  'Cambria',
  'Consolas',
  'Courier New',
  'Georgia',
  'Inter',
  'Segoe UI',
  'Tahoma',
  'Times New Roman',
  'Trebuchet MS',
  'Verdana'
];

let _cachedFontsPromise: Promise<string[]> | null = null;

export function getSystemFonts(): Promise<string[]> {
  if (_cachedFontsPromise) return _cachedFontsPromise;
  _cachedFontsPromise = apiFetch<SystemFontsResponse>('/api/system/fonts')
    .then((res) => (Array.isArray(res.fonts) && res.fonts.length > 0 ? res.fonts : STARTER_FONTS))
    .catch(() => STARTER_FONTS);
  return _cachedFontsPromise;
}

export interface TaskItem {
  id: number;
  workspace_id: number;
  title: string;
  notes: string;
  start_date: string;
  days: number;
  done: number;
  priority: string;
  color: string;
  created_at: string;
  updated_at: string;
}

export interface ReminderItem {
  id: number;
  workspace_id: number;
  title: string;
  due_at: string;
  done: number;
  notified: number;
  created_at: string;
}

export interface WorkflowNode {
  id: number;
  workspace_id: number;
  title: string;
  kind: string;
  x: number;
  y: number;
  notes: string;
  color: string;
  created_at: string;
}

export interface WorkflowEdge {
  id: number;
  workspace_id: number;
  source_id: number;
  target_id: number;
  label: string;
  created_at: string;
}

export interface UndoEntry {
  id: number;
  action: string;
  entity_type: string;
  entity_id: string;
  summary: string;
  undone: number;
  created_at: string;
}

export interface MemoryNote {
  id: number;
  title: string;
  content: string;
  tags: string;
  pinned: number;
  created_at: string;
  updated_at: string;
}

interface PyWebViewApi {
  get_window_state?: () => Promise<WindowState>;
  set_close_to_tray?: (enabled: boolean) => Promise<{ ok: boolean; close_to_tray: boolean }>;
  minimize?: () => Promise<{ ok: boolean }>;
  hide_to_tray?: () => Promise<{ ok: boolean; hidden?: boolean }>;
  toggle_maximize?: () => Promise<{ ok: boolean; maximized: boolean }>;
  set_title?: (title: string) => Promise<{ ok: boolean }>;
  configure_cross_app_dictation?: (
    enabled: boolean,
    hotkey: string
  ) => Promise<{ ok: boolean; enabled: boolean; hotkey?: string; registered?: boolean; error?: string }>;
  paste_to_previous_window?: (
    text: string
  ) => Promise<{ ok: boolean; copied: boolean; pasted: boolean; error?: string }>;
  close?: () => Promise<{ ok: boolean }>;
  quit_app?: () => Promise<{ ok: boolean }>;
}

declare global {
  interface Window {
    pywebview?: {
      api?: PyWebViewApi;
    };
  }
}

export function isDesktopRuntime(): boolean {
  return typeof window !== 'undefined' && Boolean(window.pywebview?.api);
}

export async function getWindowState(): Promise<WindowState> {
  if (window.pywebview?.api?.get_window_state) {
    return window.pywebview.api.get_window_state();
  }
  return { mode: 'web', frameless: false, maximized: false, title: document.title || 'Juno' };
}

export async function minimizeWindow(): Promise<void> {
  if (window.pywebview?.api?.minimize) {
    await window.pywebview.api.minimize();
  }
}

export async function toggleMaximizeWindow(): Promise<boolean> {
  if (window.pywebview?.api?.toggle_maximize) {
    const res = await window.pywebview.api.toggle_maximize();
    return Boolean(res?.maximized);
  }
  return false;
}

export async function setCloseToTray(enabled: boolean): Promise<void> {
  if (window.pywebview?.api?.set_close_to_tray) {
    await window.pywebview.api.set_close_to_tray(enabled);
  }
}

export async function configureCrossAppDictation(
  enabled: boolean,
  hotkey: string
): Promise<{ ok: boolean; enabled: boolean; hotkey?: string; registered?: boolean; error?: string }> {
  if (window.pywebview?.api?.configure_cross_app_dictation) {
    return window.pywebview.api.configure_cross_app_dictation(enabled, hotkey);
  }
  return { ok: false, enabled: false, registered: false };
}

export async function pasteToPreviousWindow(
  text: string
): Promise<{ ok: boolean; copied: boolean; pasted: boolean; error?: string }> {
  if (window.pywebview?.api?.paste_to_previous_window) {
    return window.pywebview.api.paste_to_previous_window(text);
  }
  return { ok: false, copied: false, pasted: false, error: 'Desktop bridge unavailable.' };
}

export async function hideToTray(): Promise<void> {
  window.__junoPauseAudio?.();
  if (window.pywebview?.api?.hide_to_tray) {
    await window.pywebview.api.hide_to_tray();
  }
}

export async function confirmExitDesktop(): Promise<void> {
  window.__junoShutdownAudio?.();
  if (window.pywebview?.api?.quit_app) {
    await window.pywebview.api.quit_app();
  }
}

let cachedShutdownToken = '';

export async function fetchSystemSessionToken(): Promise<string> {
  if (cachedShutdownToken) return cachedShutdownToken;
  const res = await apiFetch<{ shutdown_token: string; mode?: string }>('/api/system/session');
  cachedShutdownToken = String(res.shutdown_token || '');
  return cachedShutdownToken;
}

export async function requestSystemShutdown(): Promise<{ ok: boolean; mode?: string; message?: string }> {
  const token = await fetchSystemSessionToken();
  return apiFetch<{ ok: boolean; mode?: string; message?: string }>('/api/system/shutdown', {
    method: 'POST',
    headers: { 'X-Juno-Shutdown-Token': token },
    body: JSON.stringify({ confirm: true })
  });
}

export async function closeWindow(closeToTray = false): Promise<void> {
  if (closeToTray) {
    window.__junoPauseAudio?.();
  } else {
    window.__junoShutdownAudio?.();
  }
  if (window.pywebview?.api?.close) {
    await window.pywebview.api.close();
  }
}

// ------------------------------------------------------------------
// Health, Settings & Workspaces
// ------------------------------------------------------------------
export const getHealth = () => apiFetch<HealthInfo>('/api/health');

export const getOllamaModels = () =>
  apiFetch<{ online: boolean; models: string[]; base_url: string; error?: string }>('/api/ollama/models');

export const getSettings = () =>
  apiFetch<{ settings: Record<string, unknown>; valid_themes: string[] }>('/api/settings');

export const updateSetting = (key: string, value: unknown) =>
  apiFetch<{ setting: { key: string; value: unknown }; undo_id: number }>(`/api/settings/${encodeURIComponent(key)}`, {
    method: 'PUT',
    body: JSON.stringify({ value })
  });

export const listWorkspaces = () =>
  apiFetch<{ workspaces: Array<{ id: number; name: string; color: string; is_default: number }> }>('/api/workspaces');

export const createWorkspace = (name: string, color = '#0b72a8') =>
  apiFetch<{ workspace: { id: number; name: string; color: string } }>('/api/workspaces', {
    method: 'POST',
    body: JSON.stringify({ name, color })
  });

// ------------------------------------------------------------------
// Tasks, Reminders & Workflow
// ------------------------------------------------------------------
export const listTasks = (workspaceId?: number, includeDone = true) => {
  const params = new URLSearchParams({ include_done: String(includeDone) });
  if (workspaceId !== undefined) params.set('workspace_id', String(workspaceId));
  return apiFetch<{ tasks: TaskItem[] }>(`/api/tasks?${params}`);
};

export const createTask = (payload: {
  title: string;
  start_date?: string;
  days?: number;
  notes?: string;
  priority?: string;
  color?: string;
  workspace_id?: number;
}) =>
  apiFetch<{ task: TaskItem; undo_id: number }>('/api/tasks', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateTask = (id: number, payload: Partial<Omit<TaskItem, 'id' | 'created_at' | 'updated_at'>>) =>
  apiFetch<{ task: TaskItem; undo_id: number }>(`/api/tasks/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteTask = (id: number) =>
  apiFetch<{ deleted: boolean; id: number; undo_id: number }>(`/api/tasks/${id}`, { method: 'DELETE' });

export const listReminders = (workspaceId?: number, includeDone = true) => {
  const params = new URLSearchParams({ include_done: String(includeDone) });
  if (workspaceId !== undefined) params.set('workspace_id', String(workspaceId));
  return apiFetch<{ reminders: ReminderItem[] }>(`/api/reminders?${params}`);
};

export const createReminder = (payload: { title: string; due_at: string; workspace_id?: number }) =>
  apiFetch<{ reminder: ReminderItem; undo_id: number }>('/api/reminders', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateReminder = (id: number, payload: { title?: string; due_at?: string; done?: boolean }) =>
  apiFetch<{ reminder: ReminderItem; undo_id: number }>(`/api/reminders/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteReminder = (id: number) =>
  apiFetch<{ deleted: boolean; id: number; undo_id: number }>(`/api/reminders/${id}`, { method: 'DELETE' });

export const getWorkflow = (workspaceId = 1) =>
  apiFetch<{ nodes: WorkflowNode[]; edges: WorkflowEdge[] }>(`/api/workflow?workspace_id=${workspaceId}`);

export const createWorkflowNode = (payload: {
  title: string;
  kind?: string;
  x?: number;
  y?: number;
  notes?: string;
  color?: string;
  workspace_id?: number;
}) =>
  apiFetch<{ node: WorkflowNode; undo_id: number }>('/api/workflow/nodes', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateWorkflowNode = (id: number, payload: Partial<Omit<WorkflowNode, 'id' | 'workspace_id' | 'created_at'>>) =>
  apiFetch<{ node: WorkflowNode }>(`/api/workflow/nodes/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const listUndoEntries = (limit = 20) => apiFetch<{ entries: UndoEntry[] }>(`/api/undo?limit=${limit}`);

export const undoLastAction = () => apiFetch<{ result: Record<string, unknown> }>('/api/undo/last', { method: 'POST' });

export const undoActionById = (id: number) =>
  apiFetch<{ result: Record<string, unknown> }>(`/api/undo/${id}`, { method: 'POST' });

export const listMemoryNotes = (q = '') => {
  const qs = q.trim() ? `?q=${encodeURIComponent(q.trim())}` : '';
  return apiFetch<{ notes: MemoryNote[] }>(`/api/memory${qs}`);
};

export const createMemoryNote = (payload: { title: string; content: string; tags?: string; pinned?: boolean }) =>
  apiFetch<{ note: MemoryNote }>('/api/memory', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const updateMemoryNote = (
  id: number,
  payload: { title?: string; content?: string; tags?: string; pinned?: boolean }
) =>
  apiFetch<{ note: MemoryNote }>(`/api/memory/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteMemoryNote = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/memory/${id}`, { method: 'DELETE' });

export const getVoiceStatus = () => apiFetch<VoiceStatus>('/api/voice/status');

export const unloadVoiceModels = () =>
  apiFetch<{ unloaded_stt: boolean; unloaded_tts: boolean; status: VoiceStatus }>('/api/voice/unload', {
    method: 'POST'
  });

export const getTtsStatus = () => apiFetch<TTSStatus>('/api/voice/tts/status');

export const synthesizeTts = (payload: { text: string; voice?: string; rate?: number }) =>
  apiFetch<TTSSynthesizeResponse>('/api/voice/tts', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export async function transcribeVoice(audioBlob: Blob, language?: string): Promise<VoiceTranscriptionResult> {
  const form = new FormData();
  form.append('audio', audioBlob, 'clip.wav');
  if (language) form.append('language', language);
  const res = await fetch('/api/voice/transcribe', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const raw = await res.text().catch(() => res.statusText);
    let msg = raw || `HTTP ${res.status}`;
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown; message?: unknown };
      if (typeof parsed.detail === 'string' && parsed.detail.trim()) msg = parsed.detail;
      else if (typeof parsed.message === 'string' && parsed.message.trim()) msg = parsed.message;
    } catch {
      // keep raw text
    }
    throw new Error(msg);
  }
  return (await res.json()) as VoiceTranscriptionResult;
}

export const getReminderNotifications = () =>
  apiFetch<{ notifications: ReminderNotificationEvent[] }>('/api/reminders/notifications');

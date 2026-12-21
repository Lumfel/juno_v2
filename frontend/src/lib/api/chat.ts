import { apiFetch } from './http';

import type { TaskItem, ReminderItem } from './system';

import type { LedgerSummary } from './ledger';

export type ChatMode = 'friend' | 'editor' | 'workspace' | 'translate_polish';

export interface ChatMessage {
  id: number;
  session_id: string;
  mode: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  model: string;
  created_at: string;
}

export interface ChatStreamHandlers {
  onMeta?: (meta: { intent: string; session_id: string; mode: string }) => void;
  onToken?: (delta: string) => void;
  onTool?: (event: { tool: string; arguments: Record<string, unknown>; result: Record<string, unknown> }) => void;
  onDone?: (done: { content: string; intent: string; undo_ids: number[]; assistant_message_id: number }) => void;
  onError?: (message: string) => void;
}

export const listChats = (sessionId = 'default', limit = 50) =>
  apiFetch<{ messages: ChatMessage[] }>(`/api/chats?session_id=${encodeURIComponent(sessionId)}&limit=${limit}`);

export const searchChats = (q: string) =>
  apiFetch<{ results: ChatMessage[] }>(`/api/chats/search?q=${encodeURIComponent(q)}`);

export const getDailyBrief = (workspaceId = 1) =>
  apiFetch<{
    workspace_id: number;
    open_tasks_count: number;
    open_tasks: TaskItem[];
    open_reminders_count: number;
    open_reminders: ReminderItem[];
    ledger: LedgerSummary & { currency: string };
  }>(`/api/daily-brief?workspace_id=${workspaceId}`);

export async function streamChat(
  payload: { message: string; session_id?: string; mode?: ChatMode; model?: string },
  handlers: ChatStreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  let reader: ReadableStreamDefaultReader<Uint8Array> | null = null;
  let gotTerminal = false;
  try {
    const res = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal
    });
    if (!res.ok || !res.body) {
      const errText = await res.text().catch(() => res.statusText);
      gotTerminal = true;
      handlers.onError?.(errText || `HTTP ${res.status}`);
      return;
    }

    reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    const dispatchBlock = (block: string) => {
      let eventName = 'message';
      const dataLines: string[] = [];
      for (const line of block.split(/\r?\n/)) {
        if (line.startsWith('event:')) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          dataLines.push(line.slice(5).trim());
        }
      }
      if (!dataLines.length) return;
      const raw = dataLines.join('\n');
      try {
        const parsed = JSON.parse(raw);
        if (eventName === 'meta') handlers.onMeta?.(parsed);
        else if (eventName === 'token') handlers.onToken?.(String(parsed.delta ?? ''));
        else if (eventName === 'tool') handlers.onTool?.(parsed);
        else if (eventName === 'done') {
          gotTerminal = true;
          handlers.onDone?.(parsed);
        } else if (eventName === 'error') {
          gotTerminal = true;
          handlers.onError?.(String(parsed.message || 'Unknown stream error'));
        }
      } catch {
        // Ignore malformed partial frames
      }
    };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
      let sepIndex = buffer.indexOf('\n\n');
      while (sepIndex !== -1) {
        const block = buffer.slice(0, sepIndex).trim();
        buffer = buffer.slice(sepIndex + 2);
        if (block) dispatchBlock(block);
        sepIndex = buffer.indexOf('\n\n');
      }
    }
    buffer += decoder.decode().replace(/\r\n/g, '\n');
    if (buffer.trim()) {
      dispatchBlock(buffer.trim());
    }
    if (!gotTerminal && !signal?.aborted) {
      handlers.onError?.('Stream ended before completion.');
    }
  } catch (err) {
    if (signal?.aborted || (err instanceof DOMException && err.name === 'AbortError')) {
      return;
    }
    if (!gotTerminal) {
      handlers.onError?.(err instanceof Error ? err.message || err.name : String(err));
    }
  } finally {
    try {
      reader?.releaseLock();
    } catch {
      // Ignore already-released reader
    }
  }
}

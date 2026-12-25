<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import { LocalAudioRecorder } from '../lib/audioRecorder';
  import {
    getDailyBrief,
    listChats,
    searchChats,
    streamChat,
    transcribeVoice,
    type ChatMessage,
    type ChatMode
  } from '../lib/bridge';
  import type { PageId } from '../lib/particleEngine';

  interface Props {
    assistantName: string;
    activeModel: string;
    handoffPrompt?: { text: string; mode: ChatMode; id: number } | null;
    onNavigate: (page: PageId) => void;
    onNotify: (msg: string, undoId?: number) => void;
    onWorkspaceMutated: () => void;
  }

  let {
    assistantName,
    activeModel,
    handoffPrompt = null,
    onNavigate,
    onNotify,
    onWorkspaceMutated
  }: Props = $props();

  interface UiMessage {
    key: string;
    role: 'user' | 'assistant' | 'act' | 'err';
    content: string;
  }

  let sessionId = $state('default');
  let chatMode = $state<ChatMode>('friend');
  let messages = $state<UiMessage[]>([]);
  let inputText = $state('');
  let streaming = $state(false);
  let searchQuery = $state('');
  let searchResults = $state<ChatMessage[]>([]);
  let micListening = $state(false);
  let micTranscribing = $state(false);
  let recorder: LocalAudioRecorder | null = null;
  let logEl = $state<HTMLDivElement | null>(null);
  let inputEl = $state<HTMLTextAreaElement | null>(null);
  let lastHandoffId = 0;

  const MODE_DESCS: Record<ChatMode, string> = {
    friend: 'Friend mode · Modelfile persona active (zero system prompt in pure chat)',
    editor: 'Editor mode · careful grammar & clarity polish',
    translate_polish: 'Translate polish · natural EN / TL / Hiligaynon phrasing',
    workspace: 'Workspace mode · tasks, reminders & ledger actions'
  };

  let searchDebounceTimer: ReturnType<typeof setTimeout> | null = null;

  async function scrollToBottom(force = false) {
    await tick();
    if (!logEl) return;
    const distFromBottom = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight;
    if (force || distFromBottom <= 48) {
      logEl.scrollTop = logEl.scrollHeight;
    }
  }

  function stopStreaming() {
    if (!streaming) return;
    streamEpoch += 1;
    activeStreamCtrl?.abort();
    activeStreamCtrl = null;
    streaming = false;
    onNotify('Stopped response stream.');
  }

  async function copyMessageText(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      onNotify('Copied message to clipboard.');
    } catch {
      onNotify('Unable to copy to clipboard.');
    }
  }

  async function loadHistory() {
    try {
      const res = await listChats(sessionId, 60);
      messages = res.messages
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .map((m) => ({
          key: `db-${m.id}`,
          role: m.role === 'user' ? 'user' : 'assistant',
          content: m.content
        }));
      await scrollToBottom();
    } catch {
      // Keep current messages if backend temporarily unavailable
    }
  }

  let activeStreamCtrl: AbortController | null = null;
  let streamEpoch = 0;

  async function sendMessage(overrideText?: string, overrideMode?: ChatMode) {
    const text = (overrideText ?? inputText).trim();
    if (!text || streaming) return;

    const modeToUse = overrideMode ?? chatMode;
    if (!overrideText) inputText = '';

    messages = [...messages, { key: `u-${Date.now()}`, role: 'user', content: text }];
    const aiKey = `a-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    messages = [...messages, { key: aiKey, role: 'assistant', content: '' }];
    streaming = true;
    activeStreamCtrl?.abort();
    const ctrl = new AbortController();
    activeStreamCtrl = ctrl;
    const myEpoch = ++streamEpoch;
    await scrollToBottom();

    let acc = '';
    try {
      await streamChat(
        {
          message: text,
          session_id: sessionId,
          mode: modeToUse,
          model: activeModel || undefined
        },
        {
          onToken(delta) {
            if (myEpoch !== streamEpoch) return;
            acc += delta;
            messages = messages.map((m) => (m.key === aiKey ? { ...m, content: acc } : m));
            void scrollToBottom();
          },
          onTool(ev) {
            if (myEpoch !== streamEpoch) return;
            const summary = `Action: ${ev.tool}(${JSON.stringify(ev.arguments)})`;
            const idx = messages.findIndex((m) => m.key === aiKey);
            const actMsg: UiMessage = {
              key: `act-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
              role: 'act',
              content: summary
            };
            if (idx >= 0) {
              messages = [...messages.slice(0, idx), actMsg, ...messages.slice(idx)];
            } else {
              messages = [...messages, actMsg];
            }
            onWorkspaceMutated();
          },
          onDone(done) {
            if (myEpoch !== streamEpoch) return;
            messages = messages.map((m) => (m.key === aiKey ? { ...m, content: done.content || acc || '...' } : m));
            if (done.undo_ids && done.undo_ids.length > 0) {
              onNotify(`Juno completed a ${done.intent} action.`, done.undo_ids[done.undo_ids.length - 1]);
              onWorkspaceMutated();
            }
          },
          onError(errMsg) {
            if (myEpoch !== streamEpoch) return;
            messages = messages.filter((m) => m.key !== aiKey);
            messages = [
              ...messages,
              {
                key: `err-${Date.now()}`,
                role: 'err',
                content: `Could not reach Ollama (${errMsg}). Make sure Ollama is running locally.`
              }
            ];
            inputText = text;
          }
        },
        ctrl.signal
      );
    } catch (err) {
      if (myEpoch === streamEpoch && !ctrl.signal.aborted) {
        const msg = err instanceof Error ? err.message : String(err);
        messages = messages.filter((m) => m.key !== aiKey);
        messages = [...messages, { key: `err-${Date.now()}`, role: 'err', content: `Stream error (${msg}).` }];
        inputText = text;
      }
    } finally {
      if (activeStreamCtrl === ctrl) {
        activeStreamCtrl = null;
      }
      streaming = false;
      await scrollToBottom();
      inputEl?.focus();
    }
  }

  async function runDailyBrief() {
    try {
      const brief = await getDailyBrief(1);
      const topTasks = brief.open_tasks.slice(0, 3).map((t) => `#${t.id} ${t.title}`).join(', ');
      const nextRem = brief.open_reminders[0];
      const net = (brief.ledger.net_cents / 100).toFixed(2);
      const summary = [
        `Quiet daily brief — ${brief.open_tasks_count} open task(s)${topTasks ? ` (${topTasks})` : ''}.`,
        nextRem ? `Next reminder: "${nextRem.title}" (${nextRem.due_at}).` : 'No pending reminders.',
        `Ledger net balance: ${brief.ledger.currency} ${net}.`
      ].join(' ');
      messages = [
        ...messages,
        { key: `u-brief-${Date.now()}`, role: 'user', content: 'Give me a calm daily brief.' },
        { key: `a-brief-${Date.now()}`, role: 'assistant', content: summary }
      ];
      await scrollToBottom();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Unable to load daily brief.');
    }
  }

  function startNewSession() {
    streamEpoch += 1;
    activeStreamCtrl?.abort();
    activeStreamCtrl = null;
    streaming = false;
    sessionId = `chat-${Date.now()}`;
    messages = [];
    onNotify('Started a fresh conversation.');
  }

  function scheduleSearch() {
    if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
    searchDebounceTimer = setTimeout(() => {
      searchDebounceTimer = null;
      void runSearch();
    }, 250);
  }

  async function runSearch() {
    const q = searchQuery.trim();
    if (!q) {
      searchResults = [];
      return;
    }
    try {
      const res = await searchChats(q);
      searchResults = res.results;
    } catch {
      searchResults = [];
    }
  }

  async function toggleVoiceMic() {
    // rules.md Voice UX: ALWAYS place transcribed text into input for edit-before-send (never auto-send).
    if (micTranscribing) return;
    if (!recorder) recorder = new LocalAudioRecorder();

    if (!micListening) {
      try {
        await recorder.start();
        micListening = true;
        onNotify('Listening locally… click mic again to transcribe on CPU (0 GB VRAM).');
      } catch (err) {
        micListening = false;
        onNotify(err instanceof Error ? err.message : 'Unable to access microphone.');
      }
      return;
    }

    micListening = false;
    micTranscribing = true;
    onNotify('Transcribing locally with faster-whisper (CPU int8)…');
    try {
      const wavBlob = await recorder.stop();
      const res = await transcribeVoice(wavBlob);
      if (res.text) {
        inputText = inputText.trim() ? `${inputText.trim()} ${res.text}` : res.text;
        onNotify(`Transcribed in ${res.duration_ms} ms (CPU int8) — review & press Enter.`);
      } else {
        onNotify('No speech detected in clip.');
      }
      await tick();
      inputEl?.focus();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Local voice transcription failed.');
    } finally {
      micTranscribing = false;
    }
  }

  onDestroy(() => {
    streamEpoch += 1;
    if (searchDebounceTimer) {
      clearTimeout(searchDebounceTimer);
      searchDebounceTimer = null;
    }
    activeStreamCtrl?.abort();
    activeStreamCtrl = null;
    recorder?.dispose();
    recorder = null;
  });

  function handleKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape' && streaming) {
      e.preventDefault();
      stopStreaming();
      return;
    }
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void sendMessage();
    }
  }

  $effect(() => {
    if (handoffPrompt && handoffPrompt.id !== lastHandoffId) {
      lastHandoffId = handoffPrompt.id;
      chatMode = handoffPrompt.mode;
      inputText = handoffPrompt.text;
      void tick().then(() => inputEl?.focus());
    }
  });

  onMount(() => {
    void loadHistory();
  });
</script>

<!-- Original Juno Chat Continuity with Subtle Layered Mode Pill, Daily Brief, Voice Mic & FTS5 Search -->
<section class="chat-page">
  <div class="aerogel-rain chat-shell">
    <!-- Subtle top bar -->
    <div class="chat-head hairline-b">
      <div class="head-left">
        <h2 class="chat-title font-juno-serif">{assistantName}</h2>
        <p class="chat-sub">{MODE_DESCS[chatMode]}</p>
      </div>

      <div class="head-controls">
        <div class="mode-pill inner-fill" role="group" aria-label="Chat mode">
          <button
            type="button"
            class="mode-btn"
            class:active={chatMode === 'friend'}
            onclick={() => (chatMode = 'friend')}
          >
            Friend
          </button>
          <button
            type="button"
            class="mode-btn"
            class:active={chatMode === 'editor'}
            onclick={() => (chatMode = 'editor')}
          >
            Editor
          </button>
          <button
            type="button"
            class="mode-btn"
            class:active={chatMode === 'translate_polish'}
            onclick={() => (chatMode = 'translate_polish')}
          >
            Translate
          </button>
        </div>

        <button type="button" class="pill-action inner-fill" onclick={runDailyBrief}>
          Daily Brief
        </button>
        <button type="button" class="pill-action inner-fill" onclick={startNewSession}>
          + New
        </button>
        <button type="button" class="pill-action muted inner-fill" onclick={() => onNavigate('workspace')}>
          Work →
        </button>
      </div>
    </div>

    <!-- Subtle FTS5 history search strip -->
    <div class="search-strip hairline-b">
      <input
        type="search"
        bind:value={searchQuery}
        oninput={scheduleSearch}
        placeholder="Search past conversations (SQLite FTS5)..."
        class="search-input"
      />
      {#if searchResults.length > 0}
        <span class="search-count">{searchResults.length} match(es)</span>
      {/if}
    </div>

    {#if searchQuery.trim() && searchResults.length > 0}
      <div class="search-results hairline-b">
        {#each searchResults.slice(0, 5) as hit (hit.id)}
          <button
            type="button"
            class="search-hit"
            onclick={() => {
              inputText = hit.content;
              searchQuery = '';
              searchResults = [];
              void tick().then(() => inputEl?.focus());
            }}
            title="Insert matched message into composer"
          >
            <span class="hit-role">{hit.role}</span>
            <span class="hit-text">{hit.content}</span>
          </button>
        {/each}
      </div>
    {/if}

    <!-- Clean Original Message Log (.me / .ai / .act / .empty crescent) -->
    <div class="chat-log" bind:this={logEl} aria-live="polite">
      {#if messages.length === 0}
        <div class="empty-state">
          <div class="crescent" aria-hidden="true"></div>
          <p class="empty-title">Say hello whenever you are ready.</p>
          <p class="empty-hint">
            Pure Friend chat sends zero system prompt so your Modelfile persona speaks directly.
          </p>
        </div>
      {:else}
        {#each messages as m (m.key)}
          {#if m.role === 'user'}
            <div class="msg me">{m.content}</div>
          {:else if m.role === 'assistant'}
            <div class="msg ai">
              <span>{m.content || (streaming ? '…' : '')}</span>
              {#if m.content.trim() && !streaming}
                <div class="msg-actions">
                  <button
                    type="button"
                    class="msg-tts-btn"
                    title="Copy message"
                    aria-label="Copy message"
                    onclick={() => void copyMessageText(m.content)}
                  >
                    📋
                  </button>
                  <button
                    type="button"
                    class="msg-tts-btn"
                    title="Read aloud offline (Juno Orb TTS)"
                    aria-label="Read message aloud"
                    onclick={() =>
                      window.dispatchEvent(
                        new CustomEvent('juno:open-voice-orb', {
                          detail: { mode: 'tts', text: m.content, autoStartTts: true }
                        })
                      )}
                  >
                    🔊
                  </button>
                </div>
              {/if}
            </div>
          {:else if m.role === 'act'}
            <div class="act">{m.content}</div>
          {:else}
            <div class="err">{m.content}</div>
          {/if}
        {/each}
      {/if}
    </div>

    <!-- Clean Composer with Subtle Edit-Before-Send Voice Mic -->
    <form
      class="chat-form hairline-t"
      onsubmit={(e) => {
        e.preventDefault();
        void sendMessage();
      }}
    >
      <button
        type="button"
        class="mic-btn inner-fill"
        class:recording={micListening}
        onclick={toggleVoiceMic}
        title="Push-to-talk local voice (CPU faster-whisper · edit before send)"
        aria-label="Voice input"
      >
        <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            d="M12 1a4 4 0 00-4 4v6a4 4 0 008 0V5a4 4 0 00-4-4zM5 11a7 7 0 0014 0M12 18v5m-4 0h8"
          />
        </svg>
      </button>

      <textarea
        bind:this={inputEl}
        bind:value={inputText}
        rows="1"
        onkeydown={handleKeydown}
        placeholder="Talk to me... (Enter to send, Shift+Enter for new line)"
        class="chat-input inner-fill"
        disabled={streaming}
      ></textarea>

      {#if streaming}
        <button
          type="button"
          class="orange-pop-cta send-btn stop-btn"
          onclick={stopStreaming}
          title="Stop streaming response (Esc)"
        >
          ■ Stop
        </button>
      {:else}
        <button type="submit" class="orange-pop-cta send-btn" disabled={!inputText.trim()}>
          Send
        </button>
      {/if}
    </form>
  </div>
</section>

<style>
  .chat-page {
    max-width: 920px;
    margin: 0 auto;
    padding: 24px 24px 36px;
  }
  .chat-shell {
    border-radius: 24px;
    display: flex;
    flex-direction: column;
    height: calc(100vh - 132px);
    min-height: 520px;
  }
  .chat-head {
    padding: 14px 20px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .chat-title {
    margin: 0;
    font-size: 16px;
    letter-spacing: 0.08em;
    font-weight: 400;
  }
  .chat-sub {
    margin: 2px 0 0;
    font-size: 11px;
    color: var(--muted);
  }
  .head-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .mode-pill {
    display: inline-flex;
    padding: 2px;
    border-radius: 999px;
    font-size: 11px;
  }
  .mode-btn {
    padding: 4px 11px;
    border-radius: 999px;
    color: var(--muted);
    transition: all 0.16s ease;
  }
  .mode-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .pill-action {
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 11px;
    color: var(--accent);
  }
  .pill-action.muted {
    color: var(--muted);
  }
  .pill-action:hover {
    opacity: 0.9;
  }
  .search-strip {
    padding: 8px 20px;
    display: flex;
    align-items: center;
    gap: 10px;
    background: rgba(var(--bg-rgb), 0.16);
  }
  .search-input {
    flex: 1;
    background: transparent;
    border: none;
    outline: none;
    font-size: 12px;
    color: var(--ink);
  }
  .search-input::placeholder {
    color: var(--muted);
    opacity: 0.72;
  }
  .search-count {
    font-size: 11px;
    color: var(--accent);
  }
  .search-results {
    padding: 8px 20px;
    background: rgba(var(--bg-rgb), 0.28);
    display: flex;
    flex-direction: column;
    gap: 6px;
    max-height: 120px;
    overflow-y: auto;
  }
  .search-hit {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 12px;
    text-align: left;
    padding: 3px 6px;
    border-radius: 7px;
    width: 100%;
  }
  .search-hit:hover {
    background: rgba(var(--accent-rgb), 0.14);
  }
  .msg-actions {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    margin-left: 6px;
    vertical-align: middle;
  }
  .hit-role {
    text-transform: uppercase;
    font-size: 10px;
    color: var(--accent);
    min-width: 56px;
  }
  .hit-text {
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .chat-log {
    flex: 1;
    overflow-y: auto;
    padding: 20px;
    display: flex;
    flex-direction: column;
    gap: 11px;
    background: rgba(var(--bg-rgb), 0.22);
  }
  .msg {
    max-width: 82%;
    padding: 10px 15px;
    border-radius: 16px;
    font-size: 14px;
    line-height: 1.55;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  .msg.me {
    align-self: flex-end;
    background: var(--brand);
    color: var(--brand-ink);
    border-bottom-right-radius: 4px;
  }
  .msg.ai {
    position: relative;
    align-self: flex-start;
    background: rgba(var(--panel-rgb), 0.72);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
    color: var(--ink);
    border-bottom-left-radius: 4px;
  }
  .msg-tts-btn {
    margin-left: 8px;
    padding: 1px 6px;
    border-radius: 8px;
    font-size: 11px;
    opacity: 0.55;
    color: var(--accent);
    vertical-align: middle;
    transition: opacity 0.14s ease, background 0.14s ease;
  }
  .msg.ai:hover .msg-tts-btn,
  .msg-tts-btn:focus-visible {
    opacity: 1;
    background: rgba(var(--accent-rgb), 0.14);
  }
  .act {
    align-self: flex-start;
    font-size: 12.5px;
    color: var(--muted);
    border-left: 3px solid var(--accent);
    padding-left: 10px;
  }
  .err {
    align-self: center;
    color: var(--warn);
    font-size: 13px;
    text-align: center;
    padding: 6px 12px;
  }
  .empty-state {
    margin: auto;
    text-align: center;
    color: var(--muted);
    max-width: 380px;
  }
  .crescent {
    width: 44px;
    height: 44px;
    margin: 0 auto 14px;
    border-radius: 50%;
    box-shadow: inset -11px 0 0 0 var(--accent);
  }
  .empty-title {
    margin: 0 0 6px;
    color: var(--ink);
    font-size: 15px;
  }
  .empty-hint {
    margin: 0;
    font-size: 12px;
    line-height: 1.55;
  }
  .chat-form {
    padding: 12px 16px;
    display: flex;
    align-items: center;
    gap: 10px;
    background: rgba(var(--bg-rgb), 0.24);
  }
  .mic-btn {
    width: 38px;
    height: 38px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    color: var(--accent);
  }
  .mic-btn.recording {
    background: var(--pop-orange);
    color: #fff;
    box-shadow: 0 0 18px rgba(255, 122, 61, 0.55);
  }
  .chat-input {
    flex: 1;
    resize: none;
    border-radius: 14px;
    padding: 9px 14px;
    font-size: 14px;
    line-height: 1.4;
    outline: none;
    max-height: 130px;
  }
  .chat-input:focus {
    border-color: var(--accent);
  }
  .send-btn {
    padding: 9px 18px;
    font-size: 13px;
    flex-shrink: 0;
  }
  .send-btn:disabled {
    opacity: 0.45;
    cursor: default;
  }
</style>

<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import {
    getTtsStatus,
    getVoiceStatus,
    pasteToPreviousWindow,
    synthesizeTts,
    transcribeVoice,
    type TTSClause,
    type TTSStatus,
    type VoiceStatus
  } from '../../lib/bridge';
  import { LocalAudioRecorder } from '../../lib/audioRecorder';
  import {
    applyDictationVoiceCommands,
    insertTextAtEditableTarget,
    revertDictationUndoRecord,
    type DictationUndoRecord
  } from '../../lib/dictationCommands';
  import { engineScheduler } from '../../lib/engineScheduler';
  import { THEMES, hexToRgbTuple, type ThemeKey } from '../../lib/themes';

  interface Props {
    open: boolean;
    openSeq?: number;
    themeKey: ThemeKey;
    desktopMode: boolean;
    initialMode?: 'dictate' | 'tts';
    crossAppMode?: boolean;
    autoStartDictation?: boolean;
    autoStartTts?: boolean;
    initialText?: string;
    ttsRate: number;
    getCursorTarget: () => HTMLElement | null;
    getCursorRange?: () => Range | null;
    onRateChange: (rate: number) => void;
    onNotify: (msg: string) => void;
    onClose: () => void;
  }

  let {
    open,
    openSeq = 0,
    themeKey,
    desktopMode,
    initialMode = 'dictate',
    crossAppMode = false,
    autoStartDictation = false,
    autoStartTts = false,
    initialText = '',
    ttsRate,
    getCursorTarget,
    getCursorRange,
    onRateChange,
    onNotify,
    onClose
  }: Props = $props();

  let tab = $state<'dictate' | 'tts'>('dictate');
  let isCrossApp = $state(false);
  let voiceStatus = $state<VoiceStatus | null>(null);
  let ttsStatus = $state<TTSStatus | null>(null);

  // Dictation state
  let recording = $state(false);
  let transcribing = $state(false);
  let voiceCommandsOn = $state(true);
  let autoInsertOnStop = $state(true);
  let transcript = $state('');
  let statusNote = $state('Tap the Juno Orb to dictate offline (faster-whisper CPU).');
  let lastUndoRec: DictationUndoRecord | null = null;
  let canUndoInsert = $state(false);
  let micDevices = $state<Array<{ deviceId: string; label: string }>>([]);
  function loadSavedMicId(): string {
    try {
      return typeof localStorage !== 'undefined' ? localStorage.getItem('juno_mic_device_id') || 'default' : 'default';
    } catch {
      return 'default';
    }
  }
  let selectedMicId = $state(loadSavedMicId());
  let liveMicMeter = $state(0);

  async function refreshMicDevices() {
    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.enumerateDevices) return;
    try {
      const all = await navigator.mediaDevices.enumerateDevices();
      const inputs = all
        .filter((d) => d.kind === 'audioinput')
        .map((d, idx) => ({
          deviceId: d.deviceId || 'default',
          label: d.label?.trim() || `Microphone ${idx + 1}`
        }));
      micDevices = inputs;
    } catch {
      // ignore enumeration failures before permission grant
    }
  }

  // Hybrid TTS state
  let ttsText = $state('');
  let speaking = $state(false);
  let ttsLoading = $state(false);
  let selectedLocalVoice = $state('');
  let selectedBrowserVoice = $state('');
  let browserVoices = $state<SpeechSynthesisVoice[]>([]);
  let activeClauseIdx = $state(-1);
  let activeClauses = $state<TTSClause[]>([]);
  let activeEngineLabel = $state('Browser Speech · Prosody');

  // Plain-TS resources (strictly outside Svelte $state reactivity)
  let orbCanvas = $state<HTMLCanvasElement | null>(null);
  let recorder: LocalAudioRecorder | null = null;
  let orbRafId = 0;
  let orbPaused = false;
  let orbDestroyed = false;
  let targetAmp = 0;
  let smoothAmp = 0;
  let orbActiveMode: 'idle' | 'listening' | 'transcribing' | 'speaking' = 'idle';
  let unregOrbEngine: (() => void) | null = null;
  let unregAudioStop: (() => void) | null = null;
  let ttsRunGen = 0;
  let ttsPauseTimer: ReturnType<typeof setTimeout> | null = null;
  let activeUtterance: SpeechSynthesisUtterance | null = null;
  let activeWavAudio: HTMLAudioElement | null = null;
  let activeWavUrl: string | null = null;
  let activeWavCtx: AudioContext | null = null;
  let activeWavAnalyser: AnalyserNode | null = null;
  let wavFreqBuf: Uint8Array<ArrayBuffer> | null = null;
  let lastHandledOpenSeq = -1;
  let wasOpen = false;

  interface OrbDot {
    a: number;
    b: number;
    r: number;
    speed: number;
    size: number;
    tone: 'pearl' | 'accent' | 'star';
    phase: number;
  }

  const orbDots: OrbDot[] = Array.from({ length: 150 }, (_, i) => ({
    a: Math.random() * Math.PI * 2,
    b: (Math.random() - 0.5) * Math.PI,
    r: i < 65 ? 18 + Math.random() * 18 : 34 + Math.random() * 24,
    speed: (0.28 + Math.random() * 0.55) * (i % 2 === 0 ? 1 : -1),
    size: i < 65 ? 1.5 + Math.random() * 1.4 : 1.1 + Math.random() * 1.3,
    tone: i < 65 ? 'pearl' : i < 125 ? 'accent' : 'star',
    phase: Math.random() * Math.PI * 2
  }));

  function loadBrowserVoices() {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    const list = window.speechSynthesis.getVoices();
    if (list.length > 0) {
      browserVoices = list;
      if (!selectedBrowserVoice) {
        const eng = list.find((v) => v.lang.toLowerCase().startsWith('en') && v.localService) || list[0];
        if (eng) selectedBrowserVoice = eng.name;
      }
    }
  }

  function stopOrbLoop() {
    if (orbRafId) {
      cancelAnimationFrame(orbRafId);
      orbRafId = 0;
    }
  }

  function startOrbLoop() {
    if (orbDestroyed || orbPaused || !open || !orbCanvas || orbRafId || document.hidden) return;
    const canvas = orbCanvas;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    const size = 148;
    if (canvas.width !== Math.floor(size * dpr)) {
      canvas.width = Math.floor(size * dpr);
      canvas.height = Math.floor(size * dpr);
    }

    const draw = (now: number) => {
      if (orbDestroyed || orbPaused || !open || document.hidden) {
        orbRafId = 0;
        return;
      }
      const t = now * 0.001;

      // Compute real-time amplitude from WAV analyser, mic RMS, or TTS cadence
      if (orbActiveMode === 'speaking') {
        if (activeWavAnalyser && wavFreqBuf) {
          activeWavAnalyser.getByteTimeDomainData(wavFreqBuf);
          let sum = 0;
          for (let i = 0; i < wavFreqBuf.length; i += 4) {
            const v = (wavFreqBuf[i] - 128) / 128;
            sum += v * v;
          }
          targetAmp = Math.min(1, Math.sqrt(sum / (wavFreqBuf.length / 4)) * 3.6);
        } else {
          // Smooth synthetic syllable cadence while window.speechSynthesis speaks
          targetAmp = 0.24 + 0.34 * Math.abs(Math.sin(t * 7.2)) * (0.65 + 0.35 * Math.sin(t * 2.7));
        }
      } else if (orbActiveMode === 'transcribing') {
        targetAmp = 0.28 + 0.16 * Math.sin(t * 5.2);
      } else if (orbActiveMode === 'idle') {
        targetAmp = 0.06;
      }

      smoothAmp += (targetAmp - smoothAmp) * 0.18;

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, size, size);

      const theme = THEMES[themeKey] ?? THEMES.paul;
      const brandRgb = hexToRgbTuple(theme.brand).join(', ');
      const accentRgb = hexToRgbTuple(theme.accent).join(', ');
      const starRgb = hexToRgbTuple(theme.star).join(', ');
      const cx = size / 2;
      const cy = size / 2;

      // Outer atmospheric halo reactive to amplitude
      const haloR = 48 + smoothAmp * 20;
      const halo = ctx.createRadialGradient(cx, cy, 4, cx, cy, haloR);
      halo.addColorStop(0, `rgba(${brandRgb}, ${0.32 + smoothAmp * 0.35})`);
      halo.addColorStop(0.55, `rgba(${accentRgb}, ${0.14 + smoothAmp * 0.2})`);
      halo.addColorStop(1, `rgba(${accentRgb}, 0)`);
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy, haloR, 0, Math.PI * 2);
      ctx.fill();

      // Inner luminous Juno Pearl core
      const coreR = 16 + smoothAmp * 8 + Math.sin(t * 2.1) * 1.1;
      const core = ctx.createRadialGradient(cx - 4, cy - 4, 2, cx, cy, coreR);
      core.addColorStop(0, 'rgba(255, 255, 255, 0.96)');
      core.addColorStop(0.45, `rgba(${accentRgb}, 0.85)`);
      core.addColorStop(1, `rgba(${brandRgb}, 0.2)`);
      ctx.fillStyle = core;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
      ctx.fill();

      // Orbiting 3D-projected particle cloud
      const spinBoost = 1 + smoothAmp * 2.1;
      const expand = 1 + smoothAmp * 0.36;
      for (let i = 0; i < orbDots.length; i++) {
        const d = orbDots[i];
        const ang = d.a + t * d.speed * spinBoost;
        const elev = d.b + Math.sin(t * 0.85 + d.phase) * 0.22;
        const rad = d.r * expand + Math.sin(t * 3.1 + d.phase) * (1.2 + smoothAmp * 4.5);
        const x3 = Math.cos(ang) * Math.cos(elev) * rad;
        const y3 = Math.sin(elev) * rad;
        const z3 = Math.sin(ang) * Math.cos(elev) * rad;
        const persp = 150 / (150 + z3);
        const sx = cx + x3 * persp;
        const sy = cy + y3 * persp;
        const pr = Math.max(0.9, d.size * persp * (1 + smoothAmp * 0.35));
        const alpha = Math.max(0.22, Math.min(0.95, (persp - 0.55) * 1.45));
        const rgb = d.tone === 'pearl' ? '255, 255, 255' : d.tone === 'accent' ? accentRgb : starRgb;
        ctx.fillStyle = `rgba(${rgb}, ${alpha.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(sx, sy, pr, 0, Math.PI * 2);
        ctx.fill();
      }

      // Listening / Speaking pulse ring
      if (orbActiveMode === 'listening' || orbActiveMode === 'speaking') {
        ctx.strokeStyle =
          orbActiveMode === 'listening'
            ? `rgba(255, 122, 61, ${(0.35 + smoothAmp * 0.55).toFixed(2)})`
            : `rgba(${accentRgb}, ${(0.35 + smoothAmp * 0.5).toFixed(2)})`;
        ctx.lineWidth = 1.6 + smoothAmp * 1.6;
        ctx.beginPath();
        ctx.arc(cx, cy, 38 + smoothAmp * 16, 0, Math.PI * 2);
        ctx.stroke();
      }

      orbRafId = requestAnimationFrame(draw);
    };

    orbRafId = requestAnimationFrame(draw);
  }

  function stopTtsPlayback() {
    ttsRunGen += 1;
    activeUtterance = null;
    if (ttsPauseTimer) {
      clearTimeout(ttsPauseTimer);
      ttsPauseTimer = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
    if (activeWavAudio) {
      try {
        activeWavAudio.pause();
        activeWavAudio.src = '';
      } catch {
        // ignore
      }
      activeWavAudio = null;
    }
    if (activeWavUrl) {
      URL.revokeObjectURL(activeWavUrl);
      activeWavUrl = null;
    }
    if (activeWavCtx) {
      const c = activeWavCtx;
      activeWavCtx = null;
      activeWavAnalyser = null;
      wavFreqBuf = null;
      void c.close().catch(() => {});
    }
    speaking = false;
    activeClauseIdx = -1;
    engineScheduler.setPlaybackActive('voice-tts', false);
    if (!recording && !transcribing) {
      orbActiveMode = 'idle';
      targetAmp = 0.06;
    }
  }

  function cancelRecording() {
    recorder?.cancel();
    recording = false;
    transcribing = false;
    liveMicMeter = 0;
    if (!speaking) {
      orbActiveMode = 'idle';
      targetAmp = 0.06;
    }
  }

  async function toggleDictation() {
    if (transcribing) return;
    if (speaking) stopTtsPlayback();

    if (!recorder) {
      recorder = new LocalAudioRecorder();
    }

    if (recording) {
      recording = false;
      transcribing = true;
      orbActiveMode = 'transcribing';
      statusNote = 'Transcribing offline on CPU (faster-whisper int8)…';
      try {
        const wavBlob = await recorder.stop();
        const res = await transcribeVoice(wavBlob);
        const rawText = (res.text || '').trim();
        if (!rawText) {
          statusNote = 'No speech detected — tap the Orb to try again.';
        } else {
          const processed = voiceCommandsOn
            ? applyDictationVoiceCommands(rawText)
            : { text: rawText, undoRequested: false };
          if (processed.undoRequested) {
            handleUndoLastInsert();
          } else {
            transcript = processed.text;
            statusNote = `Transcribed in ${res.duration_ms} ms (${res.language}).`;
            if (isCrossApp && desktopMode) {
              await handlePasteToPreviousApp();
            } else if (autoInsertOnStop) {
              const ok = handleInsertAtCursor(true);
              if (ok) {
                statusNote = `Inserted at cursor (${res.duration_ms} ms). Say "undo" to revert.`;
              }
            }
          }
        }
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Offline transcription failed.';
        statusNote = msg;
        onNotify(msg);
      } finally {
        transcribing = false;
        if (!speaking) {
          orbActiveMode = 'idle';
          targetAmp = 0.06;
        }
      }
      return;
    }

    try {
      await recorder.start({
        deviceId: selectedMicId,
        onLevel: (rms) => {
          targetAmp = Math.max(0.08, rms);
          liveMicMeter = Math.min(100, Math.round(rms * 100));
        }
      });
      void refreshMicDevices();
      recording = true;
      orbActiveMode = 'listening';
      statusNote = isCrossApp
        ? 'Listening… tap the Orb when done to paste into your previous app.'
        : 'Listening… say "comma", "period", "new paragraph", or "undo".';
    } catch (err) {
      recording = false;
      liveMicMeter = 0;
      orbActiveMode = 'idle';
      const msg = err instanceof Error ? err.message : 'Microphone access denied.';
      statusNote = msg;
      onNotify(msg);
    }
  }

  function handleInsertAtCursor(silentIfMissing = false): boolean {
    const clean = transcript.trim();
    if (!clean) return false;
    const target = getCursorTarget();
    const savedRange = getCursorRange?.() ?? null;
    const { inserted, undoRecord } = insertTextAtEditableTarget(target, clean, savedRange);
    if (inserted) {
      lastUndoRec = undoRecord;
      canUndoInsert = true;
      onNotify('Inserted dictated text at cursor.');
      return true;
    }
    if (!silentIfMissing) {
      onNotify('Click inside Word, Slides, Chat, or any text box first, then click Insert.');
    }
    return false;
  }

  function handleUndoLastInsert() {
    if (revertDictationUndoRecord(lastUndoRec)) {
      lastUndoRec = null;
      canUndoInsert = false;
      statusNote = 'Reverted last dictated insertion.';
      onNotify('Reverted last dictated insertion.');
    } else {
      statusNote = 'Nothing to undo.';
    }
  }

  async function handleCopyTranscript() {
    const clean = transcript.trim();
    if (!clean) return;
    try {
      await navigator.clipboard.writeText(clean);
      onNotify('Copied transcript to clipboard.');
    } catch {
      onNotify('Clipboard copy unavailable.');
    }
  }

  async function handlePasteToPreviousApp() {
    const clean = transcript.trim();
    if (!clean) return;
    const res = await pasteToPreviousWindow(clean);
    if (res.pasted) {
      statusNote = 'Pasted cleanly into previous app.';
      onNotify('Pasted into previous OS window.');
    } else if (res.copied) {
      statusNote = 'Copied to clipboard — press Ctrl+V in your target app.';
      onNotify('Copied to clipboard (press Ctrl+V to paste).');
    } else {
      await handleCopyTranscript();
    }
  }

  function grabPageSelection() {
    const sel = window.getSelection()?.toString().trim();
    if (sel) {
      ttsText = sel;
      return;
    }
    const target = getCursorTarget();
    if (target instanceof HTMLTextAreaElement || target instanceof HTMLInputElement) {
      const s = target.selectionStart ?? 0;
      const e = target.selectionEnd ?? 0;
      const picked = e > s ? target.value.slice(s, e).trim() : target.value.trim();
      if (picked) {
        ttsText = picked.slice(0, 4000);
        return;
      }
    } else if (target?.isContentEditable) {
      const txt = target.innerText.trim();
      if (txt) {
        ttsText = txt.slice(0, 4000);
        return;
      }
    }
    onNotify('Select text on the page or paste text into the box to read aloud.');
  }

  async function playOnnxWavBase64(b64: string, myGen: number): Promise<void> {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const blob = new Blob([bytes], { type: 'audio/wav' });
    const url = URL.createObjectURL(blob);
    activeWavUrl = url;

    const audio = new Audio(url);
    activeWavAudio = audio;
    try {
      const ctx = new AudioContext();
      const src = ctx.createMediaElementSource(audio);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      analyser.connect(ctx.destination);
      activeWavCtx = ctx;
      activeWavAnalyser = analyser;
      wavFreqBuf = new Uint8Array(new ArrayBuffer(analyser.frequencyBinCount));
    } catch {
      // Fallback to direct Audio playback if Web Audio tap fails
    }

    await new Promise<void>((resolve) => {
      audio.onended = () => resolve();
      audio.onerror = () => resolve();
      void audio.play().catch(() => resolve());
    });
    if (myGen === ttsRunGen) {
      stopTtsPlayback();
    }
  }

  async function speakClausesViaBrowser(clauses: TTSClause[], myGen: number): Promise<void> {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
      onNotify('Browser speechSynthesis is unavailable in this environment.');
      stopTtsPlayback();
      return;
    }

    window.speechSynthesis.cancel();
    // Chromium / Edge WebView2 needs a short beat after cancel() before speak() or it drops the first utterance
    await new Promise<void>((resolve) => {
      ttsPauseTimer = setTimeout(() => {
        ttsPauseTimer = null;
        resolve();
      }, 50);
    });
    if (myGen !== ttsRunGen) return;

    const currentVoices = browserVoices.length > 0 ? browserVoices : window.speechSynthesis.getVoices();
    const chosenVoice = currentVoices.find((v) => v.name === selectedBrowserVoice) ?? null;

    for (let i = 0; i < clauses.length; i++) {
      if (myGen !== ttsRunGen) return;
      const clause = clauses[i];
      activeClauseIdx = i;

      await new Promise<void>((resolve) => {
        if (myGen !== ttsRunGen) {
          resolve();
          return;
        }
        let settled = false;
        let watchdog: ReturnType<typeof setTimeout> | null = null;
        const finish = () => {
          if (settled) return;
          settled = true;
          if (watchdog) {
            clearTimeout(watchdog);
            watchdog = null;
          }
          if (activeUtterance === utt) activeUtterance = null;
          resolve();
        };

        const utt = new SpeechSynthesisUtterance(clause.text);
        // Strong reference prevents Chromium GC from killing utterance mid-sentence
        activeUtterance = utt;
        if (chosenVoice) utt.voice = chosenVoice;
        utt.lang = chosenVoice?.lang || 'en-US';
        utt.rate = Math.max(0.6, Math.min(1.6, clause.rate_scale || ttsRate));
        utt.pitch =
          clause.pitch_hint === 'rising'
            ? 1.07
            : clause.pitch_hint === 'emphatic'
              ? 1.05
              : clause.pitch_hint === 'aside'
                ? 0.94
                : 1.0;
        utt.onend = finish;
        utt.onerror = finish;
        // Safety watchdog prevents permanent UI stall if OS speech driver drops onend
        watchdog = setTimeout(finish, Math.max(4500, clause.est_duration_ms * 3 + 3500));
        window.speechSynthesis.speak(utt);
        if (window.speechSynthesis.paused) {
          try {
            window.speechSynthesis.resume();
          } catch {
            // ignore
          }
        }
      });

      if (myGen !== ttsRunGen) return;
      if (clause.pause_ms > 0 && i < clauses.length - 1) {
        await new Promise<void>((resolve) => {
          ttsPauseTimer = setTimeout(() => {
            ttsPauseTimer = null;
            resolve();
          }, Math.min(800, clause.pause_ms));
        });
      }
    }

    if (myGen === ttsRunGen) {
      stopTtsPlayback();
    }
  }

  async function toggleSpeakTts() {
    if (speaking) {
      stopTtsPlayback();
      return;
    }
    const clean = ttsText.trim();
    if (!clean) {
      grabPageSelection();
      if (!ttsText.trim()) return;
    }
    if (recording) cancelRecording();

    const myGen = ++ttsRunGen;
    ttsLoading = true;
    try {
      const res = await synthesizeTts({
        text: ttsText.trim(),
        voice: selectedLocalVoice || undefined,
        rate: ttsRate
      });
      if (myGen !== ttsRunGen) return;

      activeClauses = res.clauses;
      activeEngineLabel =
        res.engine === 'piper_onnx'
          ? `Piper ONNX · ${res.voice}`
          : res.engine === 'kokoro_onnx'
            ? `Kokoro ONNX · ${res.voice}`
            : 'Browser Speech · Prosody';
      speaking = true;
      orbActiveMode = 'speaking';
      engineScheduler.setPlaybackActive('voice-tts', true);

      if (res.audio_base64) {
        await playOnnxWavBase64(res.audio_base64, myGen);
      } else {
        await speakClausesViaBrowser(res.clauses, myGen);
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Offline TTS failed.');
      stopTtsPlayback();
    } finally {
      ttsLoading = false;
    }
  }

  function handleOrbClick() {
    if (tab === 'dictate') {
      void toggleDictation();
    } else {
      void toggleSpeakTts();
    }
  }

  function handleCloseModal() {
    cancelRecording();
    stopTtsPlayback();
    stopOrbLoop();
    onClose();
  }

  $effect(() => {
    // Track ONLY open state & explicit openSeq trigger so internal voice/tab switches never re-run this effect!
    const isOpenNow = open;
    const seqNow = openSeq;

    if (!isOpenNow) {
      if (wasOpen) {
        wasOpen = false;
        cancelRecording();
        stopTtsPlayback();
        stopOrbLoop();
      }
      return;
    }

    const isFreshOpen = !wasOpen || seqNow !== lastHandledOpenSeq;
    wasOpen = true;
    if (!isFreshOpen) return;
    lastHandledOpenSeq = seqNow;

    const reqMode = initialMode;
    const reqCrossApp = crossAppMode;
    const reqText = initialText;
    const reqAutoDictate = autoStartDictation;
    const reqAutoTts = autoStartTts;

    tab = reqMode;
    isCrossApp = reqCrossApp;
    if (reqText) {
      ttsText = reqText;
    }

    // Run voice discovery, API status checks & orb startup asynchronously outside $effect dependency tracking
    void tick().then(() => {
      loadBrowserVoices();
      void refreshMicDevices();
      startOrbLoop();
      void Promise.all([
        getVoiceStatus().then((v) => (voiceStatus = v)).catch(() => {}),
        getTtsStatus().then((t) => (ttsStatus = t)).catch(() => {})
      ]);
      if (reqAutoDictate && !recording && !transcribing) {
        tab = 'dictate';
        void toggleDictation();
      } else if (reqAutoTts && reqText.trim()) {
        tab = 'tts';
        if (speaking) stopTtsPlayback();
        void toggleSpeakTts();
      }
    });
  });

  onMount(() => {
    loadBrowserVoices();
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.addEventListener?.('voiceschanged', loadBrowserVoices);
    }
    unregOrbEngine = engineScheduler.registerEngine({
      id: 'voice-orb-modal',
      activePages: '*',
      pause: () => {
        orbPaused = true;
        stopOrbLoop();
      },
      resume: () => {
        orbPaused = false;
        if (open) startOrbLoop();
      },
      dispose: () => {
        orbDestroyed = true;
        stopOrbLoop();
      }
    });
    unregAudioStop = engineScheduler.registerAudioStopper(() => {
      cancelRecording();
      stopTtsPlayback();
    });
  });

  onDestroy(() => {
    orbDestroyed = true;
    stopOrbLoop();
    unregOrbEngine?.();
    unregAudioStop?.();
    stopTtsPlayback();
    recorder?.dispose();
    recorder = null;
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.removeEventListener?.('voiceschanged', loadBrowserVoices);
    }
  });
</script>

{#if open}
  <div
    class="orb-modal aerogel-rain no-print"
    role="dialog"
    aria-label="Juno Orb Voice and Offline TTS"
  >
    <header class="orb-head hairline-b">
      <div class="orb-tabs inner-fill" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'dictate'}
          class="orb-tab"
          class:active={tab === 'dictate'}
          onclick={() => (tab = 'dictate')}
        >
          Dictate
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'tts'}
          class="orb-tab"
          class:active={tab === 'tts'}
          onclick={() => (tab = 'tts')}
        >
          Read Aloud
        </button>
      </div>
      <button
        type="button"
        class="orb-close"
        onclick={handleCloseModal}
        title="Close Juno Orb (Esc)"
        aria-label="Close voice modal"
      >×</button>
    </header>

    <!-- Reactive Juno Particle Orb -->
    <div class="orb-stage">
      <button
        type="button"
        class="orb-hit"
        class:is-live={recording || speaking}
        onclick={handleOrbClick}
        title={tab === 'dictate'
          ? recording
            ? 'Stop recording and transcribe offline'
            : 'Tap to start offline dictation'
          : speaking
            ? 'Stop reading aloud'
            : 'Tap to read aloud offline'}
        aria-label={tab === 'dictate' ? 'Toggle dictation' : 'Toggle read aloud'}
      >
        <canvas bind:this={orbCanvas} class="orb-canvas" width="148" height="148"></canvas>
      </button>
      <div class="orb-state-pill">
        {#if recording}
          ● Listening (Offline CPU)
        {:else if transcribing}
          ◌ Transcribing…
        {:else if speaking}
          ♪ Speaking · {activeEngineLabel}
        {:else if tab === 'dictate'}
          Tap Orb to Speak &amp; Write
        {:else}
          {ttsStatus?.onnx_ready ? 'Local ONNX Ready' : 'Offline Prosody TTS Ready'}
        {/if}
      </div>
    </div>

    {#if tab === 'dictate'}
      <div class="orb-body">
        <p class="orb-status">{statusNote}</p>

        {#if recording}
          <div class="orb-meter-track" aria-label="Live microphone input level">
            <div class="orb-meter-fill" style="width:{Math.max(4, liveMicMeter)}%;"></div>
          </div>
        {/if}

        {#if micDevices.length > 0}
          <select
            class="orb-sel inner-fill"
            value={selectedMicId}
            disabled={recording || transcribing}
            aria-label="Microphone input device"
            title="Select physical microphone (avoid Stereo Mix / loopback)"
            onchange={(e) => {
              selectedMicId = (e.currentTarget as HTMLSelectElement).value;
              try {
                localStorage.setItem('juno_mic_device_id', selectedMicId);
              } catch {
                // ignore
              }
            }}
          >
            <option value="default">Default Microphone</option>
            {#each micDevices as d (d.deviceId)}
              {#if d.deviceId !== 'default'}
                <option value={d.deviceId}>{d.label}</option>
              {/if}
            {/each}
          </select>
        {/if}

        <textarea
          class="orb-textarea inner-fill"
          rows="3"
          bind:value={transcript}
          placeholder="Your offline transcript appears here (edit before inserting or enable auto-insert)…"
          aria-label="Dictation transcript"
        ></textarea>

        <div class="orb-checks">
          <label class="orb-chk" title="Convert spoken comma, period, new paragraph, and undo">
            <input type="checkbox" bind:checked={voiceCommandsOn} />
            <span>Voice punctuation</span>
          </label>
          {#if !isCrossApp}
            <label class="orb-chk" title="Automatically insert at cursor when dictation stops">
              <input type="checkbox" bind:checked={autoInsertOnStop} />
              <span>Auto-insert</span>
            </label>
          {/if}
        </div>

        <div class="orb-actions">
          <button
            type="button"
            class="orb-primary"
            class:recording={recording}
            disabled={transcribing}
            onclick={() => void toggleDictation()}
          >
            {recording ? '■ Stop' : transcribing ? '…' : '🎙 Dictate'}
          </button>

          {#if isCrossApp && desktopMode}
            <button
              type="button"
              class="orb-btn inner-fill"
              disabled={!transcript.trim()}
              onclick={() => void handlePasteToPreviousApp()}
              title="Paste cleanly into the previously focused OS window"
            >
              Paste to App
            </button>
          {:else}
            <button
              type="button"
              class="orb-btn inner-fill"
              disabled={!transcript.trim()}
              onclick={() => handleInsertAtCursor(false)}
              title="Insert at active cursor in Word, Slides, Chat, or any input"
            >
              Insert
            </button>
          {/if}

          <button
            type="button"
            class="orb-btn inner-fill"
            disabled={!canUndoInsert}
            onclick={handleUndoLastInsert}
            title="Undo last dictated insertion"
          >
            Undo
          </button>

          <button
            type="button"
            class="orb-btn inner-fill"
            disabled={!transcript.trim()}
            onclick={() => void handleCopyTranscript()}
            title="Copy transcript"
          >
            Copy
          </button>
        </div>

        {#if voiceStatus && !voiceStatus.model_cached}
          <p class="orb-hint">
            Whisper CPU model (`int8`) goes in <code>models/whisper/</code> — 0 GB VRAM.
          </p>
        {/if}
      </div>
    {:else}
      <div class="orb-body">
        <div class="orb-tts-top">
          <button type="button" class="orb-mini inner-fill" onclick={grabPageSelection} title="Pull selected or active editor text">
            Grab Selection
          </button>
          <span class="orb-rate-lbl">{ttsRate.toFixed(2)}×</span>
          <input
            type="range"
            min="0.6"
            max="1.6"
            step="0.05"
            value={ttsRate}
            class="juno-slider orb-rate-slider"
            aria-label="Speech speed"
            oninput={(e) => onRateChange(Number((e.currentTarget as HTMLInputElement).value))}
          />
        </div>

        <textarea
          class="orb-textarea inner-fill"
          rows="3"
          bind:value={ttsText}
          placeholder="Paste text or click Grab Selection to read aloud offline (Markdown &amp; numbers auto-normalized)…"
          aria-label="Text to read aloud"
        ></textarea>

        <div class="orb-voice-row">
          {#if ttsStatus && ttsStatus.models.length > 0}
            <select
              class="orb-sel inner-fill"
              bind:value={selectedLocalVoice}
              aria-label="Local ONNX voice model"
            >
              <option value="">Browser Speech (Instant)</option>
              {#each ttsStatus.models as m (m.id)}
                <option value={m.id}>{m.name} ({m.kind.toUpperCase()} ONNX)</option>
              {/each}
            </select>
          {:else if browserVoices.length > 0}
            <select
              class="orb-sel inner-fill"
              bind:value={selectedBrowserVoice}
              aria-label="Offline system voice"
            >
              {#each browserVoices as v (v.name + v.lang)}
                <option value={v.name}>{v.name} ({v.lang})</option>
              {/each}
            </select>
          {/if}
        </div>

        {#if speaking && activeClauseIdx >= 0 && activeClauses[activeClauseIdx]}
          <div class="orb-clause inner-fill" title="Active prosody clause">
            “{activeClauses[activeClauseIdx].text}”
          </div>
        {/if}

        <div class="orb-actions">
          <button
            type="button"
            class="orb-primary"
            disabled={ttsLoading}
            onclick={() => void toggleSpeakTts()}
          >
            {speaking ? '■ Stop' : ttsLoading ? 'Preparing…' : '🔊 Speak'}
          </button>
          <button
            type="button"
            class="orb-btn inner-fill"
            disabled={!ttsText.trim() || speaking}
            onclick={() => (ttsText = '')}
          >
            Clear
          </button>
        </div>

        {#if ttsStatus}
          <p class="orb-hint">{ttsStatus.hint}</p>
        {/if}
      </div>
    {/if}
  </div>
{/if}

<style>
  .orb-modal {
    position: fixed;
    right: 20px;
    bottom: 42px;
    z-index: 120;
    width: min(340px, 92vw);
    border-radius: 22px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.95));
    border: 1px solid rgba(var(--accent-rgb), 0.3);
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.36);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  .orb-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 12px;
    gap: 8px;
  }

  .orb-tabs {
    display: inline-flex;
    padding: 2px;
    border-radius: 10px;
    gap: 2px;
  }

  .orb-tab {
    padding: 4px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    font-weight: 500;
    color: var(--muted);
  }

  .orb-tab.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }

  .orb-close {
    width: 24px;
    height: 24px;
    border-radius: 8px;
    color: var(--muted);
    font-size: 16px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .orb-close:hover {
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.14);
  }

  .orb-stage {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 8px 12px 4px;
    gap: 4px;
  }

  .orb-hit {
    width: 148px;
    height: 148px;
    border-radius: 999px;
    padding: 0;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: transform 0.18s ease;
  }

  .orb-hit:hover {
    transform: scale(1.03);
  }

  .orb-hit.is-live {
    transform: scale(1.04);
  }

  .orb-canvas {
    width: 148px;
    height: 148px;
    display: block;
  }

  .orb-state-pill {
    font-size: 11px;
    font-weight: 600;
    color: var(--accent);
    letter-spacing: 0.02em;
    text-align: center;
  }

  .orb-body {
    padding: 8px 14px 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .orb-status {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
    line-height: 1.4;
    text-align: center;
  }

  .orb-meter-track {
    width: 100%;
    height: 5px;
    border-radius: 999px;
    background: rgba(var(--accent-rgb), 0.16);
    overflow: hidden;
  }

  .orb-meter-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--brand), var(--pop-orange, #ff7a3d));
    transition: width 0.06s linear;
  }

  .orb-textarea {
    width: 100%;
    resize: vertical;
    min-height: 64px;
    max-height: 140px;
    border-radius: 10px;
    padding: 7px 9px;
    font-size: 12px;
    line-height: 1.45;
    color: var(--ink);
    font-family: inherit;
    outline: none;
  }

  .orb-checks {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 11px;
    color: var(--muted);
  }

  .orb-chk {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    cursor: pointer;
  }

  .orb-actions {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }

  .orb-primary {
    flex: 1;
    padding: 7px 12px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 600;
    background: var(--brand);
    color: var(--brand-ink);
    white-space: nowrap;
  }

  .orb-primary.recording {
    background: var(--pop-orange, #ff7a3d);
    color: #fff;
  }

  .orb-btn {
    padding: 7px 10px;
    border-radius: 10px;
    font-size: 11.5px;
    color: var(--ink);
  }

  .orb-btn:disabled,
  .orb-primary:disabled {
    opacity: 0.42;
    cursor: not-allowed;
  }

  .orb-tts-top {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .orb-mini {
    padding: 4px 9px;
    border-radius: 8px;
    font-size: 11px;
    color: var(--ink);
    white-space: nowrap;
  }

  .orb-rate-lbl {
    font-size: 11px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    min-width: 34px;
    text-align: right;
  }

  .orb-rate-slider {
    flex: 1;
  }

  .orb-voice-row {
    display: flex;
  }

  .orb-sel {
    width: 100%;
    padding: 6px 8px;
    border-radius: 9px;
    font-size: 11.5px;
    color: var(--ink);
    outline: none;
  }

  .orb-clause {
    padding: 6px 9px;
    border-radius: 9px;
    font-size: 11.5px;
    line-height: 1.4;
    color: var(--ink);
    border-left: 3px solid var(--brand);
  }

  .orb-hint {
    margin: 0;
    font-size: 10.5px;
    line-height: 1.4;
    color: var(--muted);
  }
</style>

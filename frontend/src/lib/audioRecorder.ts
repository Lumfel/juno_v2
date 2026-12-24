/**
 * Offline browser/WebView2 microphone recorder encoding mono 16 kHz PCM16 WAV.
 * Runs in plain TypeScript outside Svelte reactivity with zero external libraries.
 */

import { engineScheduler } from './engineScheduler';

function downsampleTo16k(input: Float32Array, inputRate: number): Float32Array {
  const targetRate = 16000;
  if (inputRate <= targetRate) return input;
  const ratio = inputRate / targetRate;
  const outLen = Math.max(1, Math.round(input.length / ratio));
  const out = new Float32Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(input.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    let count = 0;
    for (let j = start; j < end; j++) {
      sum += input[j];
      count += 1;
    }
    out[i] = count > 0 ? sum / count : 0;
  }
  return out;
}

function encodeWavPcm16(samples: Float32Array, sampleRate: number): Blob {
  const byteLength = 44 + samples.length * 2;
  const buffer = new ArrayBuffer(byteLength);
  const view = new DataView(buffer);

  const writeStr = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // PCM format
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); // block align
  view.setUint16(34, 16, true); // bits per sample
  writeStr(36, 'data');
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i++) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }

  return new Blob([buffer], { type: 'audio/wav' });
}

const MAX_RECORD_MS = 120_000;

export class LocalAudioRecorder {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private processor: ScriptProcessorNode | null = null;
  private source: MediaStreamAudioSourceNode | null = null;
  private muteGain: GainNode | null = null;
  private chunks: Float32Array[] = [];
  private inputRate = 16000;
  private active = false;
  private pendingStart = false;
  private startGen = 0;
  private disposed = false;
  private recordStartMs = 0;
  private maxTimer: ReturnType<typeof setTimeout> | null = null;
  private unregStream: (() => void) | null = null;
  private onLevelCb: ((rms: number) => void) | null = null;
  private readonly onAudioTeardown = () => this.cancel();

  constructor() {
    if (typeof window !== 'undefined') {
      window.addEventListener('juno:pause-audio', this.onAudioTeardown);
      window.addEventListener('juno:shutdown-audio', this.onAudioTeardown);
      window.addEventListener('pagehide', this.onAudioTeardown);
    }
  }

  isRecording(): boolean {
    return this.active;
  }

  private releaseHardware(): void {
    if (this.maxTimer) {
      clearTimeout(this.maxTimer);
      this.maxTimer = null;
    }
    if (this.processor) {
      this.processor.onaudioprocess = null;
      try {
        this.processor.disconnect();
      } catch {
        // ignore
      }
      this.processor = null;
    }
    if (this.source) {
      try {
        this.source.disconnect();
      } catch {
        // ignore
      }
      this.source = null;
    }
    if (this.muteGain) {
      try {
        this.muteGain.disconnect();
      } catch {
        // ignore
      }
      this.muteGain = null;
    }
    if (this.unregStream) {
      this.unregStream();
      this.unregStream = null;
    }
    if (this.stream) {
      this.stream.getTracks().forEach((t) => {
        try {
          t.stop();
        } catch {
          // ignore
        }
      });
      this.stream = null;
    }
    if (this.ctx) {
      const c = this.ctx;
      this.ctx = null;
      void c.close().catch(() => {});
    }
  }

  cancel(): void {
    this.startGen += 1;
    this.pendingStart = false;
    this.active = false;
    this.onLevelCb = null;
    this.releaseHardware();
    this.chunks = [];
  }

  dispose(): void {
    this.startGen += 1;
    this.pendingStart = false;
    this.disposed = true;
    this.cancel();
    if (typeof window !== 'undefined') {
      window.removeEventListener('juno:pause-audio', this.onAudioTeardown);
      window.removeEventListener('juno:shutdown-audio', this.onAudioTeardown);
      window.removeEventListener('pagehide', this.onAudioTeardown);
    }
  }

  async start(opts?: { onLevel?: (rms: number) => void; deviceId?: string }): Promise<void> {
    if (this.disposed || this.active || this.pendingStart) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error('Microphone capture is not supported in this environment.');
    }
    const myGen = ++this.startGen;
    this.pendingStart = true;
    this.onLevelCb = opts?.onLevel ?? null;
    this.chunks = [];
    const audioConstraints: MediaTrackConstraints = {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true
    };
    if (opts?.deviceId && opts.deviceId !== 'default') {
      audioConstraints.deviceId = { ideal: opts.deviceId };
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraints });
    } catch {
      // Fallback 1: plain deviceId without DSP constraints (fixes drivers rejecting AEC/NS/AGC)
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: opts?.deviceId && opts.deviceId !== 'default' ? { deviceId: opts.deviceId } : true
        });
      } catch (err2) {
        // Fallback 2: bare { audio: true } default capture device
        if (opts?.deviceId && opts.deviceId !== 'default') {
          try {
            stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          } catch (fallbackErr) {
            if (myGen === this.startGen) this.pendingStart = false;
            throw fallbackErr;
          }
        } else {
          if (myGen === this.startGen) this.pendingStart = false;
          throw err2;
        }
      }
    }

    // If cancelled, disposed, superseded, or window hidden while awaiting permission, release immediately (V2-H-04)
    if (this.disposed || myGen !== this.startGen || (typeof document !== 'undefined' && document.hidden)) {
      stream.getTracks().forEach((t) => {
        try {
          t.stop();
        } catch {
          // ignore
        }
      });
      if (myGen === this.startGen) this.pendingStart = false;
      return;
    }

    this.stream = stream;
    this.unregStream = engineScheduler.registerMediaStream(stream);
    try {
      const ctx = new AudioContext();
      if (ctx.state === 'suspended') {
        await ctx.resume();
      }
      if (this.disposed || myGen !== this.startGen || (typeof document !== 'undefined' && document.hidden)) {
        void ctx.close().catch(() => {});
        this.cancel();
        return;
      }
      this.ctx = ctx;
      this.inputRate = this.ctx.sampleRate || 16000;
      this.source = this.ctx.createMediaStreamSource(this.stream);
      this.processor = this.ctx.createScriptProcessor(4096, 1, 1);
      // Zero the output buffer directly so Chromium/WebView2 never optimizes the graph away while staying silent
      this.recordStartMs = performance.now();
      this.processor.onaudioprocess = (ev) => {
        const outCh = ev.outputBuffer.getChannelData(0);
        outCh.fill(0);
        if (!this.active || this.disposed) return;
        if (performance.now() - this.recordStartMs >= MAX_RECORD_MS) {
          this.active = false;
          this.releaseHardware();
          return;
        }
        const ch = ev.inputBuffer.getChannelData(0);
        this.chunks.push(new Float32Array(ch));
        if (this.onLevelCb) {
          let sumSq = 0;
          for (let i = 0; i < ch.length; i += 4) {
            const s = ch[i];
            sumSq += s * s;
          }
          const rms = Math.sqrt(sumSq / Math.max(1, ch.length / 4));
          this.onLevelCb(Math.min(1, rms * 5.2));
        }
      };
      this.source.connect(this.processor);
      this.processor.connect(this.ctx.destination);
      this.pendingStart = false;
      this.active = true;
      this.maxTimer = setTimeout(() => {
        if (this.active) {
          this.active = false;
          this.releaseHardware();
        }
      }, MAX_RECORD_MS);
    } catch (err) {
      this.cancel();
      throw err;
    }
  }

  async stop(): Promise<Blob> {
    this.active = false;
    this.onLevelCb = null;
    if (this.maxTimer) {
      clearTimeout(this.maxTimer);
      this.maxTimer = null;
    }
    try {
      if (this.processor) {
        this.processor.onaudioprocess = null;
        this.processor.disconnect();
      }
      this.source?.disconnect();
      this.muteGain?.disconnect();
      this.stream?.getTracks().forEach((t) => t.stop());
      if (this.ctx) {
        await this.ctx.close();
      }
    } finally {
      if (this.unregStream) {
        this.unregStream();
        this.unregStream = null;
      }
      this.processor = null;
      this.source = null;
      this.muteGain = null;
      this.stream = null;
      this.ctx = null;
    }

    const totalLen = this.chunks.reduce((acc, c) => acc + c.length, 0);
    if (totalLen === 0) {
      this.chunks = [];
      throw new Error('No microphone audio captured — check your selected input device.');
    }
    const merged = new Float32Array(totalLen);
    let offset = 0;
    for (const c of this.chunks) {
      merged.set(c, offset);
      offset += c.length;
    }
    this.chunks = [];

    const pcm16k = downsampleTo16k(merged, this.inputRate);
    return encodeWavPcm16(pcm16k, 16000);
  }
}

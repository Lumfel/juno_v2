"""On-demand local CPU speech-to-text using `faster-whisper` (`small`, CPU `int8`, 0 GB VRAM).

Strictly follows rules.md hardware & safety guardrails:
- Reserves the 6 GB RTX 4050 VRAM exclusively for Ollama (`qwen3:4b`).
- Forces `device="cpu"` and `compute_type="int8"` (0 MB GPU VRAM).
- Stores Whisper model files strictly inside `models/whisper`
  (never touches external Ollama model directories or `OLLAMA_MODELS`).
- Loads on demand on mic transcription and unloads immediately afterwards (`unload_after=True`)
  so idle overhead returns to 0 MB.
- Always returns plain text to the UI for edit-before-send (never auto-sends).
"""

from __future__ import annotations

import gc
import io
import tempfile
import threading
import time
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_WHISPER_DIR = ROOT_DIR / "models" / "whisper"


@dataclass(frozen=True)
class VoiceTranscriptionResult:
    text: str
    language: str
    duration_ms: int
    device: str = "cpu"
    compute_type: str = "int8"
    model_size: str = "small"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _decode_audio_bytes_to_float32_16k(audio_bytes: bytes, suffix: str = ".wav") -> Any:
    """Decode WAV (or general audio) bytes to 16 kHz mono float32 numpy array.

    Bypasses `faster_whisper.audio.decode_audio`'s `av.open(..., metadata_errors="ignore")`
    call which raises TypeError on newer PyAV wheels (Python 3.13/3.14).
    """
    import numpy as np

    is_wav = audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE"
    if is_wav or suffix.lower() == ".wav":
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                n_channels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                rate = wf.getframerate()
                raw_frames = wf.readframes(wf.getnframes())

            if sampwidth == 2:
                arr = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
            elif sampwidth == 1:
                arr = (np.frombuffer(raw_frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
            elif sampwidth == 4:
                arr = np.frombuffer(raw_frames, dtype=np.int32).astype(np.float32) / 2147483648.0
            else:
                raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

            if n_channels > 1 and arr.size > 0:
                usable = (arr.size // n_channels) * n_channels
                arr = arr[:usable].reshape(-1, n_channels).mean(axis=1).astype(np.float32)

            if rate > 0 and rate != 16000 and arr.size > 1:
                target_len = max(1, int(round(arr.size * (16000.0 / float(rate)))))
                x_old = np.linspace(0.0, 1.0, num=arr.size, endpoint=False)
                x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
                arr = np.interp(x_new, x_old, arr).astype(np.float32)

            return np.ascontiguousarray(arr, dtype=np.float32)
        except wave.Error:
            if is_wav:
                raise ValueError("Malformed WAV audio payload.")

    # Non-WAV fallback via PyAV without deprecated/unsupported `metadata_errors` kwarg
    import av

    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    chunks: list[Any] = []
    with av.open(io.BytesIO(audio_bytes), mode="r") as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            raise ValueError("Uploaded media contains no audio stream.")
        for frame in container.decode(audio_streams[0]):
            for resampled in resampler.resample(frame):
                plane = resampled.to_ndarray()
                chunks.append(plane.reshape(-1).astype(np.float32))
    if not chunks:
        return np.zeros((0,), dtype=np.float32)
    return np.ascontiguousarray(np.concatenate(chunks), dtype=np.float32)


class LocalVoiceTranscriber:
    """In-process CPU `faster-whisper` transcriber with strict 0 GB VRAM enforcement."""

    def __init__(
        self,
        *,
        model_size: str = "small",
        model_dir: str | Path = DEFAULT_WHISPER_DIR,
        unload_after: bool = True,
        offline_only: bool = True,
        transcribe_override: Callable[[bytes, str | None], tuple[str, str]] | None = None,
    ) -> None:
        self.model_size = model_size
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.device = "cpu"
        self.compute_type = "int8"
        self.unload_after = unload_after
        self.offline_only = offline_only
        self._override = transcribe_override
        self._lock = threading.Lock()

    @staticmethod
    def is_backend_installed() -> bool:
        try:
            import faster_whisper  # noqa: F401

            return True
        except Exception:
            return False

    def find_local_model_dir(self) -> Path | None:
        """Locate an already-downloaded CTranslate2 Whisper model directory inside `model_dir`."""
        direct = self.model_dir / self.model_size
        if (direct / "model.bin").is_file():
            return direct
        if (self.model_dir / "model.bin").is_file():
            return self.model_dir
        for candidate in self.model_dir.rglob("model.bin"):
            if self.model_size in str(candidate.parent).lower() or "whisper" in str(candidate.parent).lower():
                return candidate.parent
        return None

    def get_status(self) -> dict[str, Any]:
        installed = self.is_backend_installed() or self._override is not None
        local_path = self.find_local_model_dir()
        return {
            "available": installed,
            "backend": "faster-whisper",
            "device": self.device,
            "compute_type": self.compute_type,
            "vram_mb": 0,
            "model_size": self.model_size,
            "model_cached": local_path is not None,
            "model_dir": str(self.model_dir),
            "local_model_path": str(local_path) if local_path else None,
            "unload_after": self.unload_after,
        }

    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        *,
        suffix: str = ".wav",
        language: str | None = None,
    ) -> VoiceTranscriptionResult:
        """Transcribe audio bytes on CPU (`int8`) and immediately release model memory."""
        if not audio_bytes or len(audio_bytes) < 44:
            raise ValueError("Audio payload is empty or too short.")

        t0 = time.perf_counter()

        if self._override is not None:
            text, detected_lang = self._override(audio_bytes, language)
            elapsed = int((time.perf_counter() - t0) * 1000)
            return VoiceTranscriptionResult(
                text=text.strip(),
                language=detected_lang,
                duration_ms=elapsed,
                device=self.device,
                compute_type=self.compute_type,
                model_size=self.model_size,
            )

        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed in the local .venv."
            ) from exc

        safe_suffix = suffix if suffix.startswith(".") else f".{suffix}"
        with self._lock:
            local_dir = self.find_local_model_dir()
            if local_dir is None and self.offline_only:
                raise RuntimeError(
                    f"Offline Whisper model '{self.model_size}' not found in {self.model_dir}. "
                    "Place a CTranslate2 Whisper model there or allow one-time download."
                )

            model_source = str(local_dir) if local_dir is not None else self.model_size
            audio_pcm = _decode_audio_bytes_to_float32_16k(audio_bytes, suffix=safe_suffix)
            model = None
            try:
                model = WhisperModel(
                    model_source,
                    device="cpu",
                    compute_type="int8",
                    download_root=str(self.model_dir),
                    local_files_only=(local_dir is not None or self.offline_only),
                )
                try:
                    segments, info = model.transcribe(
                        audio_pcm,
                        language=language or None,
                        beam_size=1,
                        vad_filter=True,
                    )
                    seg_list = list(segments)
                except Exception:
                    # Fallback cleanly if Silero VAD / onnxruntime is unavailable
                    segments, info = model.transcribe(
                        audio_pcm,
                        language=language or None,
                        beam_size=1,
                        vad_filter=False,
                    )
                    seg_list = list(segments)
                text = " ".join(seg.text.strip() for seg in seg_list if seg.text.strip()).strip()
                detected = getattr(info, "language", None) or language or "en"
            finally:
                if self.unload_after and model is not None:
                    del model
                    gc.collect()

        elapsed = int((time.perf_counter() - t0) * 1000)
        return VoiceTranscriptionResult(
            text=text,
            language=str(detected),
            duration_ms=elapsed,
            device=self.device,
            compute_type=self.compute_type,
            model_size=self.model_size,
        )

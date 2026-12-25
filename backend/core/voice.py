"""On-demand local speech-to-text using `faster-whisper` with optional CUDA GPU acceleration,
warm-model caching, 4-minute idle auto-unload, and automatic CPU (`int8`) fallback.

Strictly follows rules.md hardware & safety guardrails:
- Supports `device_preference`: `"auto"` (default), `"cuda"`, or `"cpu"`.
- Registers `.venv` NVIDIA cuBLAS/cuDNN DLL directories on Windows cleanly via `os.add_dll_directory`.
- Falls back silently from CUDA (`int8_float16` -> `float16`) to CPU (`int8`) on any DLL/OOM/runtime error.
- Keeps the loaded model warm in memory for instant follow-up dictation and auto-unloads after
  `idle_unload_seconds` (default 240s / 4 minutes) to return idle VRAM/RAM to 0 MB.
- Stores Whisper model files strictly inside `models/whisper`
  (never touches external Ollama model directories or `OLLAMA_MODELS`).
- Always returns plain text to the UI for edit-before-send (never auto-sends).
"""

from __future__ import annotations

import gc
import io
import os
import site
import sys
import threading
import time
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_WHISPER_DIR = ROOT_DIR / "models" / "whisper"
VALID_VOICE_DEVICES = ("auto", "cuda", "cpu")

_CUDA_DLL_HANDLES: list[Any] = []
_CUDA_DLL_LOCK = threading.Lock()
_CUDA_DLLS_REGISTERED = False


def register_windows_cuda_dlls() -> list[str]:
    """Safely register `.venv` NVIDIA cuBLAS/cuDNN DLL directories on Windows (idempotent)."""
    global _CUDA_DLLS_REGISTERED
    if os.name != "nt":
        return []
    registered: list[str] = []
    with _CUDA_DLL_LOCK:
        if _CUDA_DLLS_REGISTERED:
            return registered
        _CUDA_DLLS_REGISTERED = True

        site_roots: list[Path] = []
        for prefix in (sys.prefix, getattr(sys, "base_prefix", "")):
            if prefix:
                site_roots.append(Path(prefix) / "Lib" / "site-packages")
        try:
            for sp in site.getsitepackages():
                site_roots.append(Path(sp))
        except Exception:
            pass

        seen: set[str] = set()
        add_dll = getattr(os, "add_dll_directory", None)
        cur_path = os.environ.get("PATH", "")
        path_parts = cur_path.split(os.pathsep) if cur_path else []
        path_lower = {p.lower() for p in path_parts}

        for sp_root in site_roots:
            for rel in (("nvidia", "cublas", "bin"), ("nvidia", "cudnn", "bin")):
                cand = sp_root.joinpath(*rel)
                key = str(cand).lower()
                if key in seen or not cand.is_dir():
                    continue
                seen.add(key)
                try:
                    if callable(add_dll):
                        _CUDA_DLL_HANDLES.append(add_dll(str(cand)))
                    if key not in path_lower:
                        path_parts.insert(0, str(cand))
                        path_lower.add(key)
                    registered.append(str(cand))
                except OSError:
                    continue

        if registered:
            os.environ["PATH"] = os.pathsep.join(path_parts)
    return registered


def detect_ctranslate2_cuda() -> bool:
    """Return True if ctranslate2 reports at least one usable CUDA device."""
    register_windows_cuda_dlls()
    try:
        import ctranslate2  # type: ignore

        return int(ctranslate2.get_cuda_device_count()) > 0
    except Exception:
        return False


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


MAX_AUDIO_SAMPLES_16K = 16000 * 600  # 10 minutes max at 16 kHz
MIN_AUDIO_SAMPLE_RATE = 8000
MAX_AUDIO_SAMPLE_RATE = 192000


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
                n_frames = wf.getnframes()

                if rate < MIN_AUDIO_SAMPLE_RATE or rate > MAX_AUDIO_SAMPLE_RATE:
                    raise ValueError(
                        f"Unsupported WAV sample rate: {rate} Hz "
                        f"(must be between {MIN_AUDIO_SAMPLE_RATE} and {MAX_AUDIO_SAMPLE_RATE} Hz)."
                    )
                if n_channels < 1 or n_channels > 8:
                    raise ValueError(f"Unsupported WAV channel count: {n_channels}.")
                est_16k_samples = int(round(n_frames * (16000.0 / float(rate))))
                if est_16k_samples > MAX_AUDIO_SAMPLES_16K:
                    raise ValueError("Audio clip exceeds maximum allowed duration (10 minutes).")
                max_raw_frames = int(round(MAX_AUDIO_SAMPLES_16K * (float(rate) / 16000.0))) + rate
                raw_frames = wf.readframes(min(n_frames, max_raw_frames + 1))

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

            if rate != 16000 and arr.size > 1:
                target_len = max(1, int(round(arr.size * (16000.0 / float(rate)))))
                if target_len > MAX_AUDIO_SAMPLES_16K:
                    raise ValueError("Audio clip exceeds maximum allowed duration (10 minutes).")
                x_old = np.linspace(0.0, 1.0, num=arr.size, endpoint=False)
                x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
                arr = np.interp(x_new, x_old, arr).astype(np.float32)

            if arr.size > MAX_AUDIO_SAMPLES_16K:
                raise ValueError("Audio clip exceeds maximum allowed duration (10 minutes).")

            return np.ascontiguousarray(arr, dtype=np.float32)
        except wave.Error:
            if is_wav:
                raise ValueError("Malformed WAV audio payload.")

    # Non-WAV fallback via PyAV without deprecated/unsupported `metadata_errors` kwarg
    import av

    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    chunks: list[Any] = []
    total_samples = 0
    try:
        with av.open(io.BytesIO(audio_bytes), mode="r") as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not audio_streams:
                raise ValueError("Uploaded media contains no audio stream.")
            for frame in container.decode(audio_streams[0]):
                for resampled in resampler.resample(frame):
                    plane = resampled.to_ndarray().reshape(-1).astype(np.float32)
                    total_samples += int(plane.size)
                    if total_samples > MAX_AUDIO_SAMPLES_16K:
                        raise ValueError("Audio clip exceeds maximum allowed duration (10 minutes).")
                    chunks.append(plane)
    except av.AVError as exc:
        raise ValueError("Malformed or unsupported audio payload.") from exc
    if not chunks:
        return np.zeros((0,), dtype=np.float32)
    return np.ascontiguousarray(np.concatenate(chunks), dtype=np.float32)


class LocalVoiceTranscriber:
    """In-process `faster-whisper` transcriber with optional CUDA acceleration,
    warm-model caching, idle auto-unload, and automatic CPU (`int8`) fallback.
    """

    def __init__(
        self,
        *,
        model_size: str = "small",
        model_dir: str | Path = DEFAULT_WHISPER_DIR,
        unload_after: bool = False,
        idle_unload_seconds: float = 240.0,
        device_preference: str = "auto",
        offline_only: bool = True,
        transcribe_override: Callable[[bytes, str | None], tuple[str, str]] | None = None,
    ) -> None:
        self.model_size = model_size
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        pref = str(device_preference or "auto").strip().lower()
        self.device_preference = pref if pref in VALID_VOICE_DEVICES else "auto"
        self.device = "cpu"
        self.active_device = "cpu"
        self.compute_type = "int8"
        self.unload_after = bool(unload_after)
        self.idle_unload_seconds = max(0.0, float(idle_unload_seconds))
        self.offline_only = offline_only
        self._override = transcribe_override
        self._lock = threading.Lock()
        self._model: Any = None
        self._model_key: tuple[str, str, str] | None = None
        self._idle_timer: threading.Timer | None = None

    @staticmethod
    def is_backend_installed() -> bool:
        try:
            import faster_whisper  # noqa: F401

            return True
        except Exception:
            return False

    @staticmethod
    def is_cuda_available() -> bool:
        return detect_ctranslate2_cuda()

    def set_device_preference(self, preference: str) -> str:
        pref = str(preference or "auto").strip().lower()
        if pref not in VALID_VOICE_DEVICES:
            raise ValueError(f"Invalid voice device preference '{preference}'. Use auto, cuda, or cpu.")
        with self._lock:
            changed = pref != self.device_preference
            self.device_preference = pref
            if changed:
                self._unload_locked()
        return self.device_preference

    def _cancel_idle_timer_locked(self) -> None:
        if self._idle_timer is not None:
            try:
                self._idle_timer.cancel()
            except Exception:
                pass
            self._idle_timer = None

    def _schedule_idle_unload_locked(self) -> None:
        self._cancel_idle_timer_locked()
        if self.unload_after or self.idle_unload_seconds <= 0 or self._model is None:
            return
        timer = threading.Timer(self.idle_unload_seconds, self.unload)
        timer.daemon = True
        timer.start()
        self._idle_timer = timer

    def _unload_locked(self) -> bool:
        self._cancel_idle_timer_locked()
        was_warm = self._model is not None
        self._model = None
        self._model_key = None
        self.active_device = "cpu"
        self.device = "cpu"
        self.compute_type = "int8"
        if was_warm:
            gc.collect()
        return was_warm

    def unload(self) -> bool:
        """Immediately release any warm Whisper model from VRAM/RAM."""
        with self._lock:
            return self._unload_locked()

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
        cuda_ok = self.is_cuda_available()
        with self._lock:
            warm = self._model is not None
            active_dev = self.active_device if warm else ("cuda" if (self.device_preference != "cpu" and cuda_ok) else "cpu")
            active_ct = self.compute_type if warm else ("int8_float16" if active_dev == "cuda" else "int8")
            pref = self.device_preference
        return {
            "available": installed,
            "backend": "faster-whisper",
            "device": active_dev,
            "active_device": active_dev,
            "cuda_available": cuda_ok,
            "device_preference": pref,
            "model_warm": warm,
            "idle_unload_seconds": self.idle_unload_seconds,
            "compute_type": active_ct,
            "vram_mb": 0 if active_dev == "cpu" else None,
            "model_size": self.model_size,
            "model_cached": local_path is not None,
            "model_dir": str(self.model_dir),
            "local_model_path": str(local_path) if local_path else None,
            "unload_after": self.unload_after,
        }

    def _candidate_configs(self) -> list[tuple[str, str]]:
        if self.device_preference != "cpu" and self.is_cuda_available():
            return [("cuda", "int8_float16"), ("cuda", "float16"), ("cpu", "int8")]
        return [("cpu", "int8")]

    def _get_or_load_model_locked(
        self,
        whisper_cls: Any,
        model_source: str,
        *,
        local_files_only: bool,
        force_cpu: bool = False,
    ) -> Any:
        candidates = [("cpu", "int8")] if force_cpu else self._candidate_configs()
        if self._model is not None and self._model_key is not None:
            cached_src, cached_dev, _cached_ct = self._model_key
            want_cuda = not force_cpu and candidates[0][0] == "cuda"
            if cached_src == model_source:
                if (not want_cuda and cached_dev == "cpu") or (want_cuda and cached_dev == "cuda"):
                    return self._model
            self._unload_locked()

        last_exc: Exception | None = None
        for dev, ctype in candidates:
            try:
                model = whisper_cls(
                    model_source,
                    device=dev,
                    compute_type=ctype,
                    download_root=str(self.model_dir),
                    local_files_only=local_files_only,
                )
                self._model = model
                self._model_key = (model_source, dev, ctype)
                self.device = dev
                self.active_device = dev
                self.compute_type = ctype
                return model
            except Exception as exc:
                last_exc = exc
                continue
        if last_exc is not None:
            raise last_exc
        raise RuntimeError("Failed to initialize WhisperModel.")

    @staticmethod
    def _run_model_transcribe(model: Any, audio_pcm: Any, language: str | None) -> tuple[str, str]:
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
        return text, str(detected)

    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        *,
        suffix: str = ".wav",
        language: str | None = None,
    ) -> VoiceTranscriptionResult:
        """Transcribe audio bytes using warm-cached CUDA (when available & enabled) or CPU (`int8`)."""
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
                device=self.active_device,
                compute_type=self.compute_type,
                model_size=self.model_size,
            )

        register_windows_cuda_dlls()
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed in the local .venv."
            ) from exc

        safe_suffix = suffix if suffix.startswith(".") else f".{suffix}"
        with self._lock:
            self._cancel_idle_timer_locked()
            local_dir = self.find_local_model_dir()
            if local_dir is None and self.offline_only:
                raise RuntimeError(
                    f"Offline Whisper model '{self.model_size}' not found in {self.model_dir}. "
                    "Place a CTranslate2 Whisper model there or allow one-time download."
                )

            model_source = str(local_dir) if local_dir is not None else self.model_size
            local_only = local_dir is not None or self.offline_only
            audio_pcm = _decode_audio_bytes_to_float32_16k(audio_bytes, suffix=safe_suffix)
            try:
                model = self._get_or_load_model_locked(
                    WhisperModel,
                    model_source,
                    local_files_only=local_only,
                    force_cpu=False,
                )
                try:
                    text, detected = self._run_model_transcribe(model, audio_pcm, language)
                except Exception:
                    if self.active_device != "cuda":
                        raise
                    # Silent runtime/OOM/DLL fallback from CUDA -> CPU int8
                    self._unload_locked()
                    model = self._get_or_load_model_locked(
                        WhisperModel,
                        model_source,
                        local_files_only=local_only,
                        force_cpu=True,
                    )
                    text, detected = self._run_model_transcribe(model, audio_pcm, language)
            finally:
                if self.unload_after:
                    self._unload_locked()
                else:
                    self._schedule_idle_unload_locked()

            used_device = self.active_device
            used_compute = self.compute_type

        elapsed = int((time.perf_counter() - t0) * 1000)
        return VoiceTranscriptionResult(
            text=text,
            language=str(detected),
            duration_ms=elapsed,
            device=used_device,
            compute_type=used_compute,
            model_size=self.model_size,
        )

"""On-demand local CPU speech-to-text using `faster-whisper` (`small`, CPU `int8`, 0 GB VRAM).

Strictly follows rules.md hardware & safety guardrails:
- Reserves the 6 GB RTX 4050 VRAM exclusively for Ollama (`qwen3:4b`).
- Forces `device="cpu"` and `compute_type="int8"` (0 MB GPU VRAM).
- Stores Whisper model files strictly inside `G:\\june\\juno_v2\\models\\whisper`
  (never touches `G:\\june\\models` or `OLLAMA_MODELS`).
- Loads on demand on mic transcription and unloads immediately afterwards (`unload_after=True`)
  so idle overhead returns to 0 MB.
- Always returns plain text to the UI for edit-before-send (never auto-sends).
"""

from __future__ import annotations

import gc
import tempfile
import threading
import time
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
                "faster-whisper is not installed in G:\\june\\juno_v2\\.venv."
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
            model = None
            try:
                model = WhisperModel(
                    model_source,
                    device="cpu",
                    compute_type="int8",
                    download_root=str(self.model_dir),
                    local_files_only=(local_dir is not None or self.offline_only),
                )
                with tempfile.TemporaryDirectory(prefix="juno_voice_") as td:
                    audio_path = Path(td) / f"clip{safe_suffix}"
                    audio_path.write_bytes(audio_bytes)
                    segments, info = model.transcribe(
                        str(audio_path),
                        language=language or None,
                        beam_size=1,
                        vad_filter=True,
                    )
                    text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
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

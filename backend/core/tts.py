"""Hybrid 100% Offline TTS + Deterministic Text Normalization & Prosody Engine.

Zero Ollama / zero LLM / zero network downloads:
- Hard-coded text normalizer strips Markdown & code blocks, expands common
  abbreviations, currencies, percentages, ordinals, years, and numbers into
  natural speakable prose.
- Deterministic prosody planner splits normalized prose into breath-sized
  clauses with punctuation-based pause (ms), rate scale, and pitch contour hints.
- Local ONNX neural TTS loader scans ONLY inside `models/tts/` with strict
  canonical `.resolve().is_relative_to(...)` path containment (CPU, 0 GB VRAM,
  never auto-downloads).
- When no local Piper/Kokoro ONNX model or runtime is installed, falls back
  cleanly to `browser_speech` so the frontend speaks immediately using
  `window.speechSynthesis` driven by the server's normalized prosody clauses.
"""

from __future__ import annotations

import base64
import gc
import io
import re
import threading
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .voice import VALID_VOICE_DEVICES, register_windows_cuda_dlls

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_TTS_DIR = ROOT_DIR / "models" / "tts"

MAX_TTS_INPUT_CHARS = 12_000
_MAX_CLAUSE_CHARS = 150

# ---------------------------------------------------------------------------
# Deterministic Number & Currency Verbalization
# ---------------------------------------------------------------------------
_ONES = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_ORDINAL_MAP = {
    "one": "first",
    "two": "second",
    "three": "third",
    "five": "fifth",
    "eight": "eighth",
    "nine": "ninth",
    "twelve": "twelfth",
}


def _int_to_words(n: int) -> str:
    """Convert an integer (up to billions) to plain English words deterministically."""
    if n < 0:
        return f"minus {_int_to_words(-n)}"
    if n < 20:
        return _ONES[n]
    if n < 100:
        t, r = divmod(n, 10)
        return _TENS[t] if r == 0 else f"{_TENS[t]} {_ONES[r]}"
    if n < 1000:
        h, r = divmod(n, 100)
        return f"{_ONES[h]} hundred" if r == 0 else f"{_ONES[h]} hundred {_int_to_words(r)}"
    for scale, label in ((1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand")):
        if n >= scale:
            major, rem = divmod(n, scale)
            if major >= 1000 and scale == 1_000_000_000:
                return " ".join(_ONES[int(d)] for d in str(n))
            head = f"{_int_to_words(major)} {label}"
            return head if rem == 0 else f"{head} {_int_to_words(rem)}"
    return str(n)


def _ordinal_to_words(n: int) -> str:
    words = _int_to_words(n)
    parts = words.split(" ")
    last = parts[-1]
    if last in _ORDINAL_MAP:
        parts[-1] = _ORDINAL_MAP[last]
    elif last.endswith("y"):
        parts[-1] = last[:-1] + "ieth"
    else:
        parts[-1] = last + "th"
    return " ".join(parts)


def _decimal_to_words(raw: str) -> str:
    clean = raw.replace(",", "")
    if "." not in clean:
        return _int_to_words(int(clean))
    int_part, frac_part = clean.split(".", 1)
    int_words = _int_to_words(int(int_part)) if int_part else "zero"
    frac_words = " ".join(_ONES[int(ch)] for ch in frac_part if ch.isdigit())
    return f"{int_words} point {frac_words}" if frac_words else int_words


_CURRENCY_UNITS: dict[str, tuple[str, str, str, str]] = {
    "$": ("dollar", "dollars", "cent", "cents"),
    "USD": ("dollar", "dollars", "cent", "cents"),
    "₱": ("peso", "pesos", "centavo", "centavos"),
    "PHP": ("peso", "pesos", "centavo", "centavos"),
    "€": ("euro", "euros", "cent", "cents"),
    "EUR": ("euro", "euros", "cent", "cents"),
    "£": ("pound", "pounds", "penny", "pence"),
    "GBP": ("pound", "pounds", "penny", "pence"),
    "¥": ("yen", "yen", "sen", "sen"),
    "JPY": ("yen", "yen", "sen", "sen"),
}

_ABBREV_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\be\.g\.(?=\s|$|[,;])", re.IGNORECASE), "for example"),
    (re.compile(r"\bi\.e\.(?=\s|$|[,;])", re.IGNORECASE), "that is"),
    (re.compile(r"\betc\.(?=\s|$|[,;])", re.IGNORECASE), "et cetera"),
    (re.compile(r"\bvs\.(?=\s|$)", re.IGNORECASE), "versus"),
    (re.compile(r"\bDr\.(?=\s)"), "Doctor"),
    (re.compile(r"\bMr\.(?=\s)"), "Mister"),
    (re.compile(r"\bMrs\.(?=\s)"), "Misses"),
    (re.compile(r"\bMs\.(?=\s)"), "Mizz"),
    (re.compile(r"\bProf\.(?=\s)"), "Professor"),
    (re.compile(r"\bSr\.(?=\s|$|[,;])"), "Senior"),
    (re.compile(r"\bJr\.(?=\s|$|[,;])"), "Junior"),
    (re.compile(r"\bSt\.(?=\s)"), "Saint"),
    (re.compile(r"\bapprox\.(?=\s)", re.IGNORECASE), "approximately"),
    (re.compile(r"\bdept\.(?=\s|$)", re.IGNORECASE), "department"),
    (re.compile(r"\bgovt\.(?=\s|$)", re.IGNORECASE), "government"),
    (re.compile(r"\bfig\.(?=\s)", re.IGNORECASE), "figure"),
    (re.compile(r"\bhrs?\.(?=\s|$)", re.IGNORECASE), "hours"),
    (re.compile(r"\bmins?\.(?=\s|$)", re.IGNORECASE), "minutes"),
    (re.compile(r"\bsec\.(?=\s|$)", re.IGNORECASE), "seconds"),
    (re.compile(r"\bAPI\b"), "A P I"),
    (re.compile(r"\bURL\b"), "U R L"),
    (re.compile(r"\bPDF\b"), "P D F"),
    (re.compile(r"\bTTS\b"), "text to speech"),
    (re.compile(r"\bVRAM\b"), "video RAM"),
    (re.compile(r"\bCPU\b"), "C P U"),
    (re.compile(r"\bGPU\b"), "G P U"),
]

_FENCED_CODE_RE = re.compile(r"```[\s\S]*?```", re.MULTILINE)
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]+\)")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_BARE_URL_RE = re.compile(r"\bhttps?://\S+", re.IGNORECASE)
_MD_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+", re.MULTILINE)
_MD_QUOTE_RE = re.compile(r"^\s{0,3}>\s?", re.MULTILINE)
_MD_BULLET_RE = re.compile(r"^\s*[-*+]\s+", re.MULTILINE)
_MD_EMPHASIS_RE = re.compile(r"(\*\*|__|~~|\*|_)(?=\S)(.+?)(?<=\S)\1")
_CURRENCY_RE = re.compile(r"(?:(USD|PHP|EUR|GBP|JPY)\s*|([$₱€£¥]))(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d{1,2}))?\b")
_PERCENT_RE = re.compile(r"\b(\d+(?:,\d{3})*(?:\.\d+)?)%")
_ORDINAL_RE = re.compile(r"\b(\d{1,4})(st|nd|rd|th)\b", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\b(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\b")


def _replace_currency(m: re.Match[str]) -> str:
    code = (m.group(1) or m.group(2) or "$").upper()
    major_str = m.group(3).replace(",", "")
    minor_str = m.group(4)
    sing, plur, sub_sing, sub_plur = _CURRENCY_UNITS.get(code, ("dollar", "dollars", "cent", "cents"))
    major = int(major_str)
    major_words = f"{_int_to_words(major)} {sing if major == 1 else plur}"
    if minor_str is not None:
        minor = int(minor_str.ljust(2, "0"))
        if minor > 0:
            return f"{major_words} and {_int_to_words(minor)} {sub_sing if minor == 1 else sub_plur}"
    return major_words


def _replace_number(m: re.Match[str]) -> str:
    raw = m.group(1)
    clean = raw.replace(",", "")
    if "." in clean:
        return _decimal_to_words(clean)
    val = int(clean)
    # Spoken four-digit calendar years (1900-2099) sound much more natural as pairs
    if len(clean) == 4 and "," not in raw and 1900 <= val <= 2099:
        hi, lo = divmod(val, 100)
        if lo == 0:
            return f"{_int_to_words(hi)} hundred"
        if lo < 10:
            if hi == 20:
                return f"two thousand {_ONES[lo]}"
            return f"{_int_to_words(hi)} oh {_ONES[lo]}"
        return f"{_int_to_words(hi)} {_int_to_words(lo)}"
    return _int_to_words(val)


def normalize_text_for_tts(raw_text: str) -> str:
    """Deterministically normalize Markdown, code, abbreviations, currency, and numbers for TTS."""
    if not raw_text or not raw_text.strip():
        return ""

    text = str(raw_text)[:MAX_TTS_INPUT_CHARS]
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 1. Strip fenced code blocks and inline Markdown syntax cleanly
    text = _FENCED_CODE_RE.sub(" ", text)
    text = _MD_IMAGE_RE.sub(lambda m: m.group(1).strip(), text)
    text = _MD_LINK_RE.sub(lambda m: m.group(1).strip(), text)
    text = _INLINE_CODE_RE.sub(lambda m: m.group(1), text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _BARE_URL_RE.sub("link", text)
    text = _MD_HEADING_RE.sub("", text)
    text = _MD_QUOTE_RE.sub("", text)
    text = _MD_BULLET_RE.sub("", text)
    for _ in range(2):
        text = _MD_EMPHASIS_RE.sub(r"\2", text)

    # 2. Expand common abbreviations & technical acronyms
    for pattern, repl in _ABBREV_PATTERNS:
        text = pattern.sub(repl, text)

    # 3. Expand currency, percentages, ordinals, and plain numbers
    text = _CURRENCY_RE.sub(_replace_currency, text)
    text = _PERCENT_RE.sub(lambda m: f"{_decimal_to_words(m.group(1))} percent", text)
    text = _ORDINAL_RE.sub(lambda m: _ordinal_to_words(int(m.group(1))), text)
    text = _NUMBER_RE.sub(_replace_number, text)

    # 4. Speakable symbols & whitespace normalization (preserve paragraph breaks)
    text = text.replace("&", " and ").replace("@", " at ")
    paragraphs = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n{2,}", text)]
    paragraphs = [p for p in paragraphs if p]
    return "\n\n".join(paragraphs)


# ---------------------------------------------------------------------------
# Deterministic Prosody Clause Planner
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ProsodyClause:
    text: str
    pause_ms: int
    rate_scale: float
    pitch_hint: str
    est_duration_ms: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _estimate_duration_ms(clause_text: str, rate_scale: float) -> int:
    words = max(1, len(clause_text.split()))
    # ~155 wpm baseline (~387 ms/word) scaled by clause rate
    ms = int((words * 385.0) / max(0.5, rate_scale))
    return max(260, ms)


def _split_long_sentence(sentence: str, max_chars: int = _MAX_CLAUSE_CHARS) -> list[str]:
    s = sentence.strip()
    if len(s) <= max_chars:
        return [s] if s else []
    # Split on semicolons, colons, em-dashes, or commas while keeping punctuation attached
    pieces = re.split(r"(?<=[;:,—–])\s+", s)
    merged: list[str] = []
    cur = ""
    for piece in pieces:
        if not piece:
            continue
        if not cur:
            cur = piece
        elif len(cur) + 1 + len(piece) <= max_chars:
            cur = f"{cur} {piece}"
        else:
            merged.append(cur)
            cur = piece
    if cur:
        merged.append(cur)

    # Hard word wrap fallback if a single comma-less run still exceeds max_chars
    final: list[str] = []
    for chunk in merged:
        if len(chunk) <= max_chars:
            final.append(chunk)
            continue
        words = chunk.split()
        buf = ""
        for w in words:
            if not buf:
                buf = w
            elif len(buf) + 1 + len(w) <= max_chars:
                buf = f"{buf} {w}"
            else:
                final.append(buf)
                buf = w
        if buf:
            final.append(buf)
    return final


def split_prosody_clauses(normalized_text: str, *, base_rate: float = 1.0) -> list[ProsodyClause]:
    """Split normalized prose into breath-sized clauses with pause, rate, and pitch hints."""
    if not normalized_text or not normalized_text.strip():
        return []

    rate_clamped = max(0.6, min(1.6, float(base_rate)))
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", normalized_text) if p.strip()]
    clauses: list[ProsodyClause] = []

    for p_idx, para in enumerate(paragraphs):
        sentences = [
            s.strip()
            for s in re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"'\)\]]))\s+", para.replace("\n", " "))
            if s.strip()
        ]
        for s_idx, sent in enumerate(sentences):
            sub_chunks = _split_long_sentence(sent)
            for c_idx, chunk in enumerate(sub_chunks):
                is_last_in_para = s_idx == len(sentences) - 1 and c_idx == len(sub_chunks) - 1
                tail = chunk[-1] if chunk else ""

                if tail == "?":
                    pause_ms = 420
                    rate_scale = round(min(1.6, rate_clamped * 1.02), 2)
                    pitch_hint = "rising"
                elif tail == "!":
                    pause_ms = 400
                    rate_scale = round(min(1.6, rate_clamped * 1.04), 2)
                    pitch_hint = "emphatic"
                elif tail == ".":
                    pause_ms = 360
                    rate_scale = round(rate_clamped, 2)
                    pitch_hint = "calm"
                elif tail in (";", ":"):
                    pause_ms = 260
                    rate_scale = round(rate_clamped, 2)
                    pitch_hint = "neutral"
                elif tail in (",", "—", "–"):
                    pause_ms = 165
                    rate_scale = round(rate_clamped, 2)
                    pitch_hint = "neutral"
                else:
                    pause_ms = 140
                    rate_scale = round(rate_clamped, 2)
                    pitch_hint = "neutral"

                if chunk.startswith("(") and chunk.endswith(")"):
                    rate_scale = round(max(0.6, rate_clamped * 0.94), 2)
                    pitch_hint = "aside"

                if is_last_in_para and p_idx < len(paragraphs) - 1:
                    pause_ms = max(pause_ms, 560)

                clauses.append(
                    ProsodyClause(
                        text=chunk,
                        pause_ms=pause_ms,
                        rate_scale=rate_scale,
                        pitch_hint=pitch_hint,
                        est_duration_ms=_estimate_duration_ms(chunk, rate_scale),
                    )
                )

    return clauses


# ---------------------------------------------------------------------------
# Canonical Path Containment for `models/tts/` (Zero Traversal / Symlink Escape)
# ---------------------------------------------------------------------------
def resolve_tts_model_path(model_name_or_path: str, tts_dir: Path = DEFAULT_TTS_DIR) -> Path:
    """Strictly validate and resolve a local `.onnx` voice model inside `models/tts/`.

    Rejects NUL bytes, path traversal (`..`), absolute paths outside `tts_dir`,
    non-`.onnx` files, and symlinks whose canonical target escapes `tts_dir`.
    """
    raw = str(model_name_or_path or "").strip()
    if not raw or "\x00" in raw:
        raise ValueError("Voice model name is empty or contains invalid characters.")

    root_resolved = Path(tts_dir).resolve(strict=False)
    candidate_raw = Path(raw)
    candidate = candidate_raw if candidate_raw.is_absolute() else (root_resolved / candidate_raw)
    resolved = candidate.resolve(strict=False)

    if not resolved.is_relative_to(root_resolved):
        raise ValueError("TTS voice model path must stay strictly inside models/tts/.")

    if resolved == root_resolved:
        raise ValueError("TTS voice model path must reference an .onnx file inside models/tts/.")

    if resolved.suffix.lower() != ".onnx":
        raise ValueError("Only local .onnx TTS voice models are supported.")

    if not resolved.is_file():
        raise FileNotFoundError(f"Local TTS model '{resolved.name}' not found inside models/tts/.")

    return resolved


# ---------------------------------------------------------------------------
# Hybrid Offline TTS Engine (Local Piper/Kokoro ONNX + Browser Fallback)
# ---------------------------------------------------------------------------
class OfflineTTSEngine:
    """Offline TTS engine with optional ONNX CUDA acceleration, warm-model cache,
    4-minute idle auto-unload, deterministic prosody, and browser fallback.
    """

    def __init__(
        self,
        *,
        model_dir: str | Path = DEFAULT_TTS_DIR,
        device_preference: str = "auto",
        idle_unload_seconds: float = 240.0,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        pref = str(device_preference or "auto").strip().lower()
        self.device_preference = pref if pref in VALID_VOICE_DEVICES else "auto"
        self.idle_unload_seconds = max(0.0, float(idle_unload_seconds))
        self.active_device = "cpu"
        self._lock = threading.Lock()
        self._voice_cache: dict[str, Any] = {}
        self._idle_timer: threading.Timer | None = None

    @staticmethod
    def _detect_onnx_runtime() -> str | None:
        try:
            import piper  # type: ignore  # noqa: F401

            return "piper_onnx"
        except Exception:
            pass
        try:
            import kokoro_onnx  # type: ignore  # noqa: F401

            return "kokoro_onnx"
        except Exception:
            pass
        return None

    @staticmethod
    def is_cuda_available() -> bool:
        register_windows_cuda_dlls()
        try:
            import onnxruntime as ort  # type: ignore

            return "CUDAExecutionProvider" in (ort.get_available_providers() or [])
        except Exception:
            return False

    def set_device_preference(self, preference: str) -> str:
        pref = str(preference or "auto").strip().lower()
        if pref not in VALID_VOICE_DEVICES:
            raise ValueError(f"Invalid TTS device preference '{preference}'. Use auto, cuda, or cpu.")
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
        if self.idle_unload_seconds <= 0 or not self._voice_cache:
            return
        timer = threading.Timer(self.idle_unload_seconds, self.unload)
        timer.daemon = True
        timer.start()
        self._idle_timer = timer

    def _unload_locked(self) -> bool:
        self._cancel_idle_timer_locked()
        was_warm = bool(self._voice_cache)
        self._voice_cache.clear()
        self.active_device = "cpu"
        if was_warm:
            gc.collect()
        return was_warm

    def unload(self) -> bool:
        """Immediately release any warm ONNX TTS voice models from VRAM/RAM."""
        with self._lock:
            return self._unload_locked()

    def list_local_models(self) -> list[dict[str, Any]]:
        """Safely list `.onnx` models strictly inside `models/tts/` (skips escaping symlinks)."""
        root_resolved = self.model_dir.resolve(strict=False)
        if not root_resolved.is_dir():
            return []

        found: list[dict[str, Any]] = []
        for entry in sorted(root_resolved.rglob("*.onnx"), key=lambda p: p.name.lower()):
            try:
                resolved = entry.resolve(strict=False)
                if not resolved.is_relative_to(root_resolved) or not resolved.is_file():
                    continue
                rel = resolved.relative_to(root_resolved).as_posix()
                has_config = Path(f"{resolved}.json").is_file()
                kind = "kokoro" if "kokoro" in resolved.name.lower() else "piper"
                found.append(
                    {
                        "id": rel,
                        "name": resolved.stem.replace("_", " ").replace("-", " "),
                        "kind": kind,
                        "has_config": has_config,
                        "size_mb": round(resolved.stat().st_size / (1024 * 1024), 2),
                    }
                )
            except OSError:
                continue
        return found

    def get_status(self) -> dict[str, Any]:
        runtime = self._detect_onnx_runtime()
        models = self.list_local_models()
        onnx_ready = bool(runtime and models)
        cuda_ok = self.is_cuda_available()
        with self._lock:
            warm = bool(self._voice_cache)
            active_dev = self.active_device if warm else ("cuda" if (self.device_preference != "cpu" and cuda_ok) else "cpu")
            pref = self.device_preference
        return {
            "offline": True,
            "vram_mb": 0 if active_dev == "cpu" else None,
            "device": active_dev,
            "active_device": active_dev,
            "cuda_available": cuda_ok,
            "device_preference": pref,
            "model_warm": warm,
            "idle_unload_seconds": self.idle_unload_seconds,
            "onnx_runtime": runtime,
            "onnx_ready": onnx_ready,
            "active_engine": runtime if onnx_ready else "browser_speech",
            "model_dir": str(self.model_dir),
            "models": models,
            "hint": (
                f"Local ONNX voice ready ({len(models)} model{'s' if len(models) != 1 else ''})."
                if onnx_ready
                else "Using instant offline browser speech with Juno's prosody engine. "
                "Drop a Piper or Kokoro .onnx voice into models/tts/ for neural TTS."
            ),
        }

    def _get_or_load_piper_voice_locked(self, model_path: Path) -> Any:
        key = str(model_path)
        cached = self._voice_cache.get(key)
        if cached is not None:
            return cached

        register_windows_cuda_dlls()
        from piper.voice import PiperVoice  # type: ignore

        cfg_path = Path(f"{model_path}.json")
        cfg_arg = str(cfg_path) if cfg_path.is_file() else None
        want_cuda = self.device_preference != "cpu" and self.is_cuda_available()
        voice = None
        if want_cuda:
            try:
                voice = PiperVoice.load(str(model_path), config_path=cfg_arg, use_cuda=True)
                self.active_device = "cuda"
            except Exception:
                voice = None
        if voice is None:
            voice = PiperVoice.load(str(model_path), config_path=cfg_arg, use_cuda=False)
            self.active_device = "cpu"
        self._voice_cache[key] = voice
        return voice

    def _synthesize_piper_wav(self, model_path: Path, text: str) -> bytes | None:
        with self._lock:
            self._cancel_idle_timer_locked()
            try:
                voice = self._get_or_load_piper_voice_locked(model_path)
                buf = io.BytesIO()
                with wave.open(buf, "wb") as wav_file:
                    voice.synthesize(text, wav_file)
                data = buf.getvalue()
                return data if len(data) > 44 else None
            except Exception:
                # If CUDA synthesis failed at runtime, evict & retry once on CPU
                if self.active_device == "cuda":
                    self._unload_locked()
                    try:
                        from piper.voice import PiperVoice  # type: ignore

                        cfg_path = Path(f"{model_path}.json")
                        voice = PiperVoice.load(
                            str(model_path),
                            config_path=str(cfg_path) if cfg_path.is_file() else None,
                            use_cuda=False,
                        )
                        self.active_device = "cpu"
                        self._voice_cache[str(model_path)] = voice
                        buf = io.BytesIO()
                        with wave.open(buf, "wb") as wav_file:
                            voice.synthesize(text, wav_file)
                        data = buf.getvalue()
                        return data if len(data) > 44 else None
                    except Exception:
                        return None
                return None
            finally:
                self._schedule_idle_unload_locked()

    def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        rate: float = 1.0,
    ) -> dict[str, Any]:
        """Normalize text, build prosody clauses, and synthesize via local ONNX or browser fallback."""
        if not text or not str(text).strip():
            raise ValueError("Text to speak cannot be empty.")

        rate_clamped = round(max(0.6, min(1.6, float(rate))), 2)
        normalized = normalize_text_for_tts(str(text))
        if not normalized:
            raise ValueError("No speakable text remained after normalization.")
        clauses = split_prosody_clauses(normalized, base_rate=rate_clamped)

        selected_model: Path | None = None
        if voice and voice.strip():
            # Strictly validate requested voice model path against models/tts/
            selected_model = resolve_tts_model_path(voice.strip(), self.model_dir)
        else:
            local = self.list_local_models()
            if local:
                try:
                    selected_model = resolve_tts_model_path(local[0]["id"], self.model_dir)
                except (ValueError, FileNotFoundError):
                    selected_model = None

        runtime = self._detect_onnx_runtime()
        audio_b64: str | None = None
        engine = "browser_speech"
        if selected_model is not None and runtime == "piper_onnx":
            wav_bytes = self._synthesize_piper_wav(selected_model, normalized)
            if wav_bytes:
                audio_b64 = base64.b64encode(wav_bytes).decode("ascii")
                engine = "piper_onnx"

        return {
            "engine": engine,
            "voice": selected_model.name if selected_model else "",
            "rate": rate_clamped,
            "normalized_text": normalized,
            "clauses": [c.to_dict() for c in clauses],
            "audio_base64": audio_b64,
            "mime_type": "audio/wav" if audio_b64 else None,
            "total_est_duration_ms": sum(c.est_duration_ms + c.pause_ms for c in clauses),
            "used_ai": False,
        }

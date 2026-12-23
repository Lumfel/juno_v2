"""Optional Opt-In Deep Offline Translator (`ctranslate2` int8 CPU, 0 GB VRAM, MADLAD-400).

Design guardrails:
- 100% offline: NEVER downloads weights or opens network connections at runtime.
- Zero GPU / 0 GB VRAM: always runs `ctranslate2.Translator(..., device="cpu", compute_type="int8")`,
  reusing the existing `ctranslate2` runtime installed for `faster-whisper`.
- Lazy-loaded: zero startup cost and zero impact on the default 0-AI Matrix translator.
- Clean fallback: if `models/translator/` has no local MADLAD-400 CTranslate2 model, returns
  `available=False` with a concise offline setup hint so `OfflineTranslator` falls back cleanly
  to the 0-AI Matrix engine.
"""

from __future__ import annotations

import importlib.util
import threading
from pathlib import Path
from typing import Any

from .japanese import kana_to_romaji

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_TRANSLATOR_MODEL_DIR = ROOT_DIR / "models" / "translator"

# Google MADLAD-400 target-language prefix tags (`<2xx>`) for all 6 Juno languages
MADLAD_LANG_TAGS: dict[str, str] = {
    "en": "<2en>",
    "tl": "<2tl>",
    "hil": "<2hil>",
    "es": "<2es>",
    "fr": "<2fr>",
    "ja": "<2ja>",
}

_TOKENIZER_JSON_NAMES: tuple[str, ...] = ("tokenizer.json",)
_SPM_MODEL_NAMES: tuple[str, ...] = ("spiece.model", "sentencepiece.model", "sentencepiece.bpe.model", "source.spm")


def _detokenize_spm_pieces(pieces: list[str]) -> str:
    """Reconstruct text from SentencePiece / Unigram `▁` subword tokens cleanly."""
    filtered = [
        p
        for p in pieces
        if p not in ("</s>", "<s>", "<pad>", "<unk>") and not (p.startswith("<2") and p.endswith(">"))
    ]
    joined = "".join(filtered).replace("▁", " ")
    return " ".join(joined.split()).strip()


class DeepOfflineTranslator:
    """Lazy, thread-safe CPU `ctranslate2` (`int8`) MADLAD-400 offline translator (0 GB VRAM)."""

    def __init__(
        self,
        model_dir: Path | str | None = None,
        *,
        allowed_root: Path | str | None = None,
        intra_threads: int = 4,
        inter_threads: int = 1,
    ) -> None:
        self.allowed_root = (
            Path(allowed_root) if allowed_root is not None else DEFAULT_TRANSLATOR_MODEL_DIR
        ).resolve(strict=False)
        raw_dir = Path(model_dir) if model_dir is not None else DEFAULT_TRANSLATOR_MODEL_DIR
        resolved_dir = raw_dir.resolve(strict=False)
        if not resolved_dir.is_relative_to(self.allowed_root):
            raise ValueError(
                f"Translator model path '{raw_dir}' escapes allowed root '{self.allowed_root}'."
            )
        self.model_dir = resolved_dir
        self.intra_threads = max(1, int(intra_threads))
        self.inter_threads = max(1, int(inter_threads))
        self._lock = threading.Lock()
        self._translator: Any = None
        self._tokenizer: Any = None
        self._tokenizer_kind: str | None = None
        self._loaded_path: Path | None = None

    def _is_within_allowed_root(self, candidate: Path) -> bool:
        try:
            resolved = candidate.resolve(strict=False)
        except OSError:
            return False
        return resolved.is_relative_to(self.allowed_root)

    @staticmethod
    def _runtime_flags() -> tuple[bool, bool, bool]:
        has_ct2 = importlib.util.find_spec("ctranslate2") is not None
        has_tok = importlib.util.find_spec("tokenizers") is not None
        has_spm = importlib.util.find_spec("sentencepiece") is not None
        return has_ct2, has_tok, has_spm

    def _discover_model_dir(self) -> tuple[Path | None, Path | None, str | None]:
        """Locate a local CTranslate2 folder (`model.bin` + tokenizer) strictly within `models/translator/`."""
        if not self._is_within_allowed_root(self.model_dir) or not self.model_dir.is_dir():
            return None, None, None

        candidates = [self.model_dir]
        try:
            subdirs = sorted(
                p
                for p in self.model_dir.iterdir()
                if p.is_dir() and self._is_within_allowed_root(p)
            )
            candidates.extend(subdirs)
        except OSError:
            pass

        _, has_tok, has_spm = self._runtime_flags()
        for folder in candidates:
            if not self._is_within_allowed_root(folder):
                continue
            model_bin = folder / "model.bin"
            if not (model_bin.is_file() and self._is_within_allowed_root(model_bin)):
                continue
            for name in _TOKENIZER_JSON_NAMES:
                tok_file = folder / name
                if tok_file.is_file() and self._is_within_allowed_root(tok_file) and has_tok:
                    return folder.resolve(strict=False), tok_file.resolve(strict=False), "tokenizers"
            for name in _SPM_MODEL_NAMES:
                spm_file = folder / name
                if spm_file.is_file() and self._is_within_allowed_root(spm_file) and has_spm:
                    return folder.resolve(strict=False), spm_file.resolve(strict=False), "sentencepiece"
            # Model exists, check if tokenizer file exists without runtime or is missing
            return folder.resolve(strict=False), None, None
        return None, None, None

    def get_status(self) -> dict[str, Any]:
        """Return availability, device/quantization info, and a concise offline setup hint."""
        has_ct2, has_tok, has_spm = self._runtime_flags()
        model_folder, tok_file, tok_kind = self._discover_model_dir()

        available = bool(has_ct2 and model_folder is not None and tok_file is not None and tok_kind is not None)
        if available:
            hint = f"Deep Offline ready ({model_folder.name}, CTranslate2 int8 CPU, 0 GB VRAM)."
        elif not has_ct2:
            hint = "ctranslate2 runtime is not installed in .venv. Using 0-AI Matrix engine."
        elif model_folder is None:
            hint = (
                "No local MADLAD-400 model found in models/translator/. "
                "Place a CTranslate2 int8 model (model.bin + tokenizer.json or spiece.model) there to enable Deep Offline."
            )
        else:
            missing_tok = "tokenizer.json" if has_tok else ("spiece.model" if has_spm else "tokenizer.json (or install sentencepiece)")
            hint = f"Found model.bin in {model_folder.name}, but missing {missing_tok}. Falling back to 0-AI Matrix."

        rel_model: str | None = None
        if model_folder is not None:
            try:
                rel_model = str(model_folder.relative_to(ROOT_DIR)).replace("\\", "/")
            except ValueError:
                rel_model = str(model_folder)

        return {
            "available": available,
            "runtime_installed": has_ct2,
            "model_dir": "models/translator",
            "resolved_model_path": rel_model,
            "tokenizer_kind": tok_kind,
            "device": "cpu",
            "compute_type": "int8",
            "vram_gb": 0,
            "supported_languages": list(MADLAD_LANG_TAGS.keys()),
            "setup_hint": hint,
        }

    def unload(self) -> None:
        """Release the loaded CTranslate2 translator and tokenizer from CPU RAM."""
        with self._lock:
            self._translator = None
            self._tokenizer = None
            self._tokenizer_kind = None
            self._loaded_path = None

    def _ensure_loaded(self) -> tuple[Any, Any, str]:
        with self._lock:
            model_folder, tok_file, tok_kind = self._discover_model_dir()
            if model_folder is None or tok_file is None or tok_kind is None:
                raise FileNotFoundError(self.get_status()["setup_hint"])
            if not (self._is_within_allowed_root(model_folder) and self._is_within_allowed_root(tok_file)):
                raise ValueError("Translator model or tokenizer escapes allowed models/translator/ directory.")

            if self._translator is not None and self._loaded_path == model_folder:
                return self._translator, self._tokenizer, self._tokenizer_kind or tok_kind

            import ctranslate2

            translator = ctranslate2.Translator(
                str(model_folder),
                device="cpu",
                compute_type="int8",
                inter_threads=self.inter_threads,
                intra_threads=self.intra_threads,
            )

            if tok_kind == "tokenizers":
                from tokenizers import Tokenizer

                tokenizer = Tokenizer.from_file(str(tok_file))
            else:
                import sentencepiece as spm

                tokenizer = spm.SentencePieceProcessor(model_file=str(tok_file))

            self._translator = translator
            self._tokenizer = tokenizer
            self._tokenizer_kind = tok_kind
            self._loaded_path = model_folder
            return translator, tokenizer, tok_kind

    def translate(
        self,
        text: str,
        *,
        source_lang: str,
        target_lang: str,
        beam_size: int = 2,
        max_decoding_length: int = 256,
    ) -> dict[str, Any] | None:
        """Translate `text` offline with local MADLAD-400 int8 CPU, or return `None` if unavailable."""
        cleaned = (text or "").strip()
        if not cleaned:
            return {"translated_text": "", "romaji": "", "model_name": ""}

        tag = MADLAD_LANG_TAGS.get(target_lang)
        if not tag or source_lang not in MADLAD_LANG_TAGS:
            return None

        status = self.get_status()
        if not status["available"]:
            return None

        try:
            translator, tokenizer, tok_kind = self._ensure_loaded()
            prompt = f"{tag} {cleaned}"

            if tok_kind == "tokenizers":
                enc = tokenizer.encode(prompt)
                src_tokens = list(enc.tokens)
            else:
                src_tokens = list(tokenizer.encode(prompt, out_type=str))

            if not src_tokens:
                return None

            results = translator.translate_batch(
                [src_tokens],
                beam_size=max(1, min(int(beam_size), 4)),
                max_decoding_length=max(32, min(int(max_decoding_length), 512)),
            )
            if not results or not results[0].hypotheses:
                return None

            hyp_tokens = list(results[0].hypotheses[0])
            if tok_kind == "tokenizers":
                ids = [tid for tok in hyp_tokens if (tid := tokenizer.token_to_id(tok)) is not None]
                decoded = tokenizer.decode(ids, skip_special_tokens=True).strip() if ids else _detokenize_spm_pieces(hyp_tokens)
            else:
                decoded = str(tokenizer.decode(hyp_tokens)).strip()

            if not decoded:
                decoded = _detokenize_spm_pieces(hyp_tokens)

            romaji = kana_to_romaji(decoded) if target_lang == "ja" else ""
            return {
                "translated_text": decoded,
                "romaji": romaji,
                "model_name": self._loaded_path.name if self._loaded_path else "madlad400",
                "tokenizer_kind": tok_kind,
            }
        except Exception:
            return None

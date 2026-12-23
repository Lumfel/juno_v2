"""6-Language Offline Rule-Based Machine Translator (RBMT).

Languages:
- English (`en`), Tagalog (`tl`), Hiligaynon (`hil`), French (`fr`), Spanish (`es`), Japanese (`ja`).

Strictly enforces rules.md & phase.md (Phase 5):
- 100% algorithmic (ZERO AI / ZERO LLM calls, ZERO external binaries).
- English-pivot + family-direct architecture:
  - Direct Austronesian (`tl <-> hil`, `en <-> tl`, `en <-> hil`) with VSO <-> SVO transfer & affix analysis.
  - Direct Romance (`fr <-> es`, `en <-> fr`, `en <-> es`) with gender agreement, adjective order, & conjugation.
  - Direct Japanese (`en <-> ja`) with pure-algorithm tokenization, SOV <-> SVO reordering, particles, & Romaji.
  - Cross-family pairs (e.g. `hil <-> ja`, `tl <-> fr`, `es <-> ja`) check direct phrase matches first, then pivot cleanly through English.
- Preserves `[?]` unknown-word markers and inline SQLite FTS5 user dictionary additions across all 6 languages.
"""

from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from ..db import JunoDatabase
from .clause_tree import ClauseNode, segment_clauses
from .deep_offline import DeepOfflineTranslator
from .japanese import (
    JA_PARTICLES,
    JA_PUNCT,
    analyze_japanese_word,
    kana_to_romaji,
    realize_japanese_verb,
    tokenize_japanese,
)
from .lexicon_data import ALL_SEED_LEXICON, SEED_LEXICON
from .matrix_transfer import (
    AustronesianRoleTagger,
    disambiguate_sense_ppmi,
    permute_austronesian_to_english,
    permute_english_to_austronesian,
    transfer_direct_tl_hil,
)
from .morphology_matrix import decompose_austronesian_matrix
from .romance import (
    EN_SUBJECT_PERSON,
    ES_SUBJECT_PERSON,
    FR_PRENOMINAL_ADJ,
    FR_SUBJECT_PERSON,
    ROMANCE_GENDER_OVERRIDES,
    analyze_romance_word,
    conjugate_romance_verb,
    expand_romance_contractions,
    inflect_romance_adjective,
    inflect_romance_article,
)

LangCode = Literal["en", "tl", "hil", "fr", "es", "ja"]
SUPPORTED_LANGUAGES: tuple[LangCode, ...] = ("en", "tl", "hil", "fr", "es", "ja")

_EN_CONTRACTIONS: dict[str, str] = {
    "i'm": "i am",
    "you're": "you are",
    "he's": "he is",
    "she's": "she is",
    "we're": "we are",
    "they're": "they are",
    "don't": "do not",
    "doesn't": "does not",
    "didn't": "did not",
    "isn't": "is not",
    "aren't": "are not",
    "wasn't": "was not",
    "weren't": "were not",
    "can't": "can not",
    "cannot": "can not",
    "couldn't": "could not",
    "wouldn't": "would not",
    "shouldn't": "should not",
    "won't": "will not",
    "let's": "let us",
    "what's": "what is",
    "where's": "where is",
}

_EN_IRREGULAR_PAST: dict[str, str] = {
    "ate": "eat",
    "drank": "drink",
    "slept": "sleep",
    "woke": "wake",
    "went": "go",
    "came": "come",
    "wrote": "write",
    "spoke": "speak",
    "saw": "see",
    "bought": "buy",
    "gave": "give",
    "took": "take",
    "knew": "know",
    "thought": "think",
    "made": "make",
    "ran": "run",
    "had": "have",
}

_EN_TO_PAST: dict[str, str] = {
    **{v: k for k, v in _EN_IRREGULAR_PAST.items()},
    "read": "read",
    "put": "put",
    "cut": "cut",
    "set": "set",
    "bring": "brought",
    "find": "found",
    "tell": "told",
    "say": "said",
    "leave": "left",
    "feel": "felt",
    "keep": "kept",
    "hold": "held",
    "send": "sent",
    "pay": "paid",
    "build": "built",
    "spend": "spent",
    "teach": "taught",
    "understand": "understood",
    "forget": "forgot",
    "choose": "chose",
    "sing": "sang",
    "swim": "swam",
    "fly": "flew",
    "wear": "wore",
    "grow": "grew",
    "lose": "lost",
    "win": "won",
    "fall": "fell",
    "rise": "rose",
    "sit": "sat",
    "stand": "stood",
    "hear": "heard",
    "meet": "met",
    "drive": "drove",
    "ride": "rode",
    "draw": "drew",
}

_EN_AUX_ASPECT: dict[str, str] = {
    "am": "progressive",
    "is": "progressive",
    "are": "progressive",
    "was": "completed",
    "were": "completed",
    "will": "contemplative",
    "shall": "contemplative",
    "did": "completed",
    "do": "base",
    "does": "base",
}
_EN_MODALS: dict[str, tuple[str, dict[str, str]]] = {
    # modal -> (aspect_hint, fallback target lemmas if standalone)
    "kept": ("progressive", {"tl": "patuloy na", "hil": "padayon nga", "en": "kept", "fr": "continuait", "es": "seguía", "ja": "続けました"}),
    "can": ("contemplative", {"tl": "maaari", "hil": "pwede", "en": "can", "fr": "peut", "es": "puede", "ja": "できます"}),
    "could": ("contemplative", {"tl": "maaari", "hil": "pwede", "en": "could", "fr": "pouvait", "es": "podía", "ja": "できました"}),
    "would": ("contemplative", {"tl": "sana", "hil": "tani", "en": "would", "fr": "voudrait", "es": "querría", "ja": "でしょう"}),
    "should": ("contemplative", {"tl": "dapat", "hil": "dapat", "en": "should", "fr": "devrait", "es": "debería", "ja": "べきです"}),
}

_TOKEN_RE = re.compile(
    r"[^\s.,!?;:¿¡]+\[\?\]"
    r"|\d+(?:[.,]\d+)*"
    r"|[A-Za-zÀ-ÖØ-öø-ÿœŒ]+(?:[-'][A-Za-zÀ-ÖØ-öø-ÿœŒ]+)*"
    r"|[\u3040-\u30ff\u3400-\u9fff]+"
    r"|[.,!?;:¿¡]"
    r"|[^\s\w.,!?;:¿¡]+"
)
_NUMBER_TOKEN_RE = re.compile(r"^\d+(?:[.,]\d+)*$")
_SYMBOL_ONLY_RE = re.compile(r"^[^\w\u3040-\u30ff\u3400-\u9fff]+$")
_SENTENCE_SPLIT_LATIN_RE = re.compile(r"(?<=[.!?])\s+")
_SENTENCE_SPLIT_JA_RE = re.compile(r"(?<=[。！？])(?=\S)")
_AUSTRO_STATIVE_VERBS = {
    "gusto", "mahal", "palangga", "luyag", "kailangan", "kinahanglan", "alam", "bal-an", "may",
}
_JA_TIME_ADVERBIAL_ROOTS = {"today", "tomorrow", "yesterday", "here", "there", "now"}

# Ordered longest-first Austronesian prefixes
_AUSTRO_PREFIXES: list[tuple[str, str]] = [
    ("nagpa", "completed"),
    ("magpa", "contemplative"),
    ("nakaka", "progressive"),
    ("naga", "progressive"),
    ("maga", "contemplative"),
    ("gina", "progressive"),
    ("pinaka", "superlative"),
    ("maka", "potential"),
    ("naka", "completed"),
    ("nag", "completed"),
    ("mag", "contemplative"),
    ("gin", "completed"),
    ("pag", "nominal"),
    ("um", "completed"),
]

_AUSTRO_SUFFIXES: tuple[str, ...] = ("han", "hin", "hon", "an", "in", "on")

_SUBJECT_PRONOUNS_EN = {"i", "you", "he", "she", "we", "they"}
_SUBJECT_PRONOUNS_PH = {"ako", "ikaw", "ka", "siya", "tayo", "kami", "kita", "sila"}
_SUBJECT_PRONOUNS_JA = {"私", "あなた", "彼", "彼女", "私たち", "彼ら"}

_DIRECT_PAIRS: set[tuple[str, str]] = {
    # Austronesian + English
    ("en", "tl"), ("tl", "en"),
    ("en", "hil"), ("hil", "en"),
    ("tl", "hil"), ("hil", "tl"),
    # Romance direct + English
    ("fr", "es"), ("es", "fr"),
    ("en", "fr"), ("fr", "en"),
    ("en", "es"), ("es", "en"),
    # Japanese + English
    ("en", "ja"), ("ja", "en"),
}


@dataclass
class MorphemeToken:
    surface: str
    root: str
    affixes: list[str] = field(default_factory=list)
    aspect: str = "base"
    focus_role: str = "base"
    pos: str = "unknown"
    target_lemma: str = ""
    target_romaji: str = ""
    gender: str = ""
    unknown: bool = False
    is_phrase: bool = False
    is_punct: bool = False


@dataclass
class TranslationResult:
    source_lang: LangCode
    target_lang: LangCode
    source_text: str
    translated_text: str
    morphemes: list[dict[str, Any]]
    unknown_words: list[str]
    stages: dict[str, Any]
    romaji: str = ""
    used_ai: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class _PhraseTrieNode:
    __slots__ = ("children", "entry")

    def __init__(self) -> None:
        self.children: dict[str, _PhraseTrieNode] = {}
        self.entry: dict[str, Any] | None = None


class OfflineTranslator:
    """Pure-Python 6-language RBMT translator backed by SQLite FTS5 `lexicon`, with optional Deep Offline mode."""

    def __init__(self, db: JunoDatabase, *, deep_model_dir: Path | str | None = None) -> None:
        self.db = db
        self.role_tagger = AustronesianRoleTagger()
        self.deep_engine = DeepOfflineTranslator(model_dir=deep_model_dir)
        self.ensure_seed_lexicon()

    def get_deep_status(self) -> dict[str, Any]:
        """Report local MADLAD-400 CTranslate2 int8 CPU availability without loading or downloading weights."""
        return self.deep_engine.get_status()

    def ensure_seed_lexicon(self) -> int:
        """Bulk-seed 6-language lexicon rows idempotently into SQLite `lexicon` in one transaction."""
        existing_fr = len(self.db.list_lexicon_all("fr"))
        if self.db.count_lexicon() >= len(ALL_SEED_LEXICON) and existing_fr >= len(ALL_SEED_LEXICON) - 10:
            return self.db.count_lexicon()
        rows = [
            (en, tl, hil, fr, es, ja, ja_romaji, pos, gender, "", 0)
            for en, tl, hil, fr, es, ja, ja_romaji, pos, gender in ALL_SEED_LEXICON
        ]
        self.db.bulk_add_lexicon_entries(rows)
        return self.db.count_lexicon()

    def import_lexicon_pack(self, content: bytes, *, filename: str) -> dict[str, Any]:
        """Bulk import offline CSV or JSONL bilingual lexicon packs into SQLite FTS5 `lexicon`."""
        ext = Path(filename or "").suffix.lower()
        if ext not in (".csv", ".jsonl", ".ndjson"):
            raise ValueError("Lexicon pack must be a .csv or .jsonl file.")
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Lexicon pack must be UTF-8 encoded text.") from exc

        records: list[dict[str, Any]] = []
        if ext == ".csv":
            for raw in csv.DictReader(io.StringIO(text)):
                if raw:
                    records.append({(k or "").strip().lower(): v for k, v in raw.items()})
        else:
            for line_no, ln in enumerate(text.splitlines(), start=1):
                s = ln.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on line {line_no}: {exc}") from exc
                if isinstance(obj, dict):
                    records.append({str(k).strip().lower(): v for k, v in obj.items()})

        batch: list[tuple[str, str, str, str, str, str, str, str, str, str, int]] = []
        skipped = 0
        for rec in records:
            en = str(rec.get("en") or rec.get("english") or "").strip()
            tl = str(rec.get("tl") or rec.get("tagalog") or rec.get("fil") or "").strip()
            hil = str(rec.get("hil") or rec.get("hiligaynon") or "").strip()
            if not en or (not tl and not hil):
                skipped += 1
                continue
            tl_v = tl or en
            hil_v = hil or tl_v
            fr = str(rec.get("fr") or rec.get("french") or "").strip()
            es = str(rec.get("es") or rec.get("spanish") or "").strip()
            ja = str(rec.get("ja") or rec.get("japanese") or "").strip()
            ja_rom = str(rec.get("ja_romaji") or rec.get("romaji") or "").strip()
            if ja and not ja_rom:
                ja_rom = kana_to_romaji(ja)
            pos = str(rec.get("pos") or rec.get("part_of_speech") or "noun").strip().lower() or "noun"
            gender = str(rec.get("gender") or "").strip().lower()
            notes = str(rec.get("notes") or "").strip()
            batch.append((en, tl_v, hil_v, fr, es, ja, ja_rom, pos, gender, notes, 1))

        imported = self.db.bulk_add_lexicon_entries(batch)
        return {
            "imported": imported,
            "skipped": skipped,
            "total": self.db.count_lexicon(),
            "filename": Path(filename).name,
            "used_ai": False,
        }

    def add_lexicon_word(
        self,
        *,
        en: str,
        tl: str = "",
        hil: str = "",
        fr: str = "",
        es: str = "",
        ja: str = "",
        ja_romaji: str = "",
        pos: str = "noun",
        gender: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        """Allow inline user additions for `[?]` unknown words across all 6 languages."""
        en_v = en.strip()
        tl_v = tl.strip() or en_v
        hil_v = hil.strip() or tl_v
        rom_v = ja_romaji.strip() or (kana_to_romaji(ja.strip()) if ja.strip() else "")
        return self.db.add_lexicon_entry(
            en_v,
            tl_v,
            hil_v,
            fr=fr.strip(),
            es=es.strip(),
            ja=ja.strip(),
            ja_romaji=rom_v,
            pos=pos,
            gender=gender,
            notes=notes,
            user_added=True,
        )

    # ------------------------------------------------------------------
    # Stage 1: Normalization & Tokenization
    # ------------------------------------------------------------------
    def _stage1_normalize(self, text: str, source_lang: LangCode) -> list[str]:
        norm = unicodedata.normalize("NFC", text or "").strip()
        norm = norm.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')

        if source_lang == "ja":
            ja_rows = self.db.list_lexicon_all("ja")
            vocab = {str(r["ja"]) for r in ja_rows if r.get("ja")}
            return tokenize_japanese(norm, vocab)

        raw_tokens = _TOKEN_RE.findall(norm)
        tokens: list[str] = []
        for tok in raw_tokens:
            if tok in ("¿", "¡"):
                continue
            if tok.endswith("[?]") or _NUMBER_TOKEN_RE.match(tok) or _SYMBOL_ONLY_RE.match(tok):
                tokens.append(tok)
                continue
            low = tok.lower()
            if source_lang == "en" and low in _EN_CONTRACTIONS:
                tokens.extend(_EN_CONTRACTIONS[low].split())
            else:
                tokens.append(low)

        if source_lang in ("fr", "es"):
            # Preserve exact phrase matches like `je t'aime` / `s'il vous plaît` before expanding contractions
            phrase_rows = self.db.list_lexicon_phrases(source_lang)
            phrase_set = {str(r[source_lang]).lower() for r in phrase_rows}
            joined = " ".join(t for t in tokens if t not in ".,!?;:")
            if joined not in phrase_set:
                tokens = expand_romance_contractions(tokens, source_lang)

        return tokens

    # ------------------------------------------------------------------
    # Stage 2: Phrase Trie (built from SQLite multi-word / JA phrase entries)
    # ------------------------------------------------------------------
    def _build_phrase_trie(self, source_lang: LangCode) -> _PhraseTrieNode:
        root = _PhraseTrieNode()
        for entry in self.db.list_lexicon_phrases(source_lang):
            raw_phrase = str(entry.get(source_lang, "")).strip()
            if not raw_phrase:
                continue
            if source_lang == "ja":
                words = [raw_phrase]
            else:
                words = _TOKEN_RE.findall(raw_phrase.lower())
                if len(words) < 2:
                    continue
            node = root
            for w in words:
                node = node.children.setdefault(w, _PhraseTrieNode())
            if node.entry is None:
                node.entry = entry
        return root

    def _stage2_phrase_match(
        self,
        tokens: list[str],
        source_lang: LangCode,
        target_lang: LangCode,
    ) -> tuple[list[MorphemeToken | str], list[str]]:
        # For single-token JA phrases or multi-word phrases in other languages
        trie = self._build_phrase_trie(source_lang)
        out: list[MorphemeToken | str] = []
        matched_phrases: list[str] = []
        i = 0
        n = len(tokens)
        while i < n:
            node = trie
            best_entry: dict[str, Any] | None = None
            best_end = i
            j = i
            while j < n and tokens[j] in node.children:
                node = node.children[tokens[j]]
                j += 1
                if node.entry is not None:
                    best_entry = node.entry
                    best_end = j
            if best_entry is not None and str(best_entry.get(target_lang, "")).strip():
                surface = "".join(tokens[i:best_end]) if source_lang == "ja" else " ".join(tokens[i:best_end])
                matched_phrases.append(surface)
                out.append(
                    MorphemeToken(
                        surface=surface,
                        root=surface,
                        pos=str(best_entry.get("pos", "phrase")),
                        target_lemma=str(best_entry[target_lang]),
                        target_romaji=str(best_entry.get("ja_romaji", "")) if target_lang == "ja" else "",
                        gender=str(best_entry.get("gender", "")),
                        unknown=False,
                        is_phrase=True,
                    )
                )
                i = best_end
            else:
                out.append(tokens[i])
                i += 1
        return out, matched_phrases

    # ------------------------------------------------------------------
    # Stage 3 & 4: Family-Specific Affix Analyzer + SQLite FTS5 Lexicon Lookup
    # ------------------------------------------------------------------
    def _lookup_exact(self, lang: str, lemma: str) -> dict[str, Any] | None:
        aliases: dict[tuple[str, str], str] = {
            ("tl", "ka"): "ikaw",
            ("hil", "ka"): "ikaw",
            ("hil", "ta"): "kita",
            ("tl", "ko"): "ako",
            ("hil", "ko"): "ako",
            ("tl", "mo"): "ikaw",
            ("hil", "mo"): "ikaw",
            ("tl", "nang"): "ng",
            ("hil", "sing"): "sang",
            ("es", "el"): "el",
            ("es", "si"): "sí",
            ("fr", "ca"): "cela",
            ("fr", "ça"): "cela",
            ("ja", "わたし"): "私",
            ("ja", "ごはん"): "ご飯",
        }
        canonical = aliases.get((lang, lemma), lemma)
        matches = self.db.lookup_lexicon_exact(lang, canonical)
        if matches:
            return matches[0]
        return None

    def _analyze_austronesian_word(
        self,
        word: str,
        source_lang: LangCode,
    ) -> tuple[str, list[str], str, str, dict[str, Any] | None]:
        vec = decompose_austronesian_matrix(word, source_lang, self._lookup_exact)
        return vec.root, vec.affixes, vec.aspect_tense, vec.focus_role, vec.lex_entry

    def _analyze_english_word(self, word: str) -> tuple[str, list[str], str, dict[str, Any] | None]:
        direct = self._lookup_exact("en", word)
        if direct is not None:
            return word, [], "base", direct

        if word in _EN_IRREGULAR_PAST:
            root = _EN_IRREGULAR_PAST[word]
            return root, ["-ed(irreg)"], "completed", self._lookup_exact("en", root)

        if word.endswith("ing") and len(word) > 5:
            for cand in (word[:-3], word[:-3] + "e", word[:-4]):
                hit = self._lookup_exact("en", cand)
                if hit is not None:
                    return cand, ["-ing"], "progressive", hit

        if word.endswith("ed") and len(word) > 4:
            for cand in (word[:-2], word[:-1]):
                hit = self._lookup_exact("en", cand)
                if hit is not None:
                    return cand, ["-ed"], "completed", hit

        if word.endswith("s") and len(word) > 3 and not word.endswith("ss"):
            cand = word[:-2] if word.endswith("es") else word[:-1]
            hit = self._lookup_exact("en", cand)
            if hit is not None:
                return cand, ["-s"], "base", hit

        return word, [], "base", None

    def _stage3_and_4_analyze_and_lookup(
        self,
        items: list[MorphemeToken | str],
        source_lang: LangCode,
        target_lang: LangCode,
    ) -> list[MorphemeToken]:
        analyzed: list[MorphemeToken] = []
        pending_aspect: str | None = None

        for item in items:
            if isinstance(item, MorphemeToken):
                analyzed.append(item)
                continue

            # Preserve nested relative clause anchors (`__REL_0__`) untouched
            if item.startswith("__REL_") and item.endswith("__"):
                analyzed.append(
                    MorphemeToken(
                        surface=item,
                        root=item,
                        pos="rel_anchor",
                        target_lemma=item,
                        unknown=False,
                    )
                )
                continue

            # Preserve already-tagged unknown tokens when pivoting
            if item.endswith("[?]"):
                clean = item[:-3]
                analyzed.append(
                    MorphemeToken(
                        surface=clean,
                        root=clean,
                        pos="unknown",
                        target_lemma=f"{clean}[?]",
                        target_romaji=f"{clean}[?]" if target_lang == "ja" else "",
                        unknown=True,
                    )
                )
                continue

            # Pass through numbers and emojis/symbols untouched (never drop or tag [?])
            if _NUMBER_TOKEN_RE.match(item):
                analyzed.append(
                    MorphemeToken(
                        surface=item,
                        root=item,
                        pos="number",
                        target_lemma=item,
                        target_romaji=item if target_lang == "ja" else "",
                        unknown=False,
                    )
                )
                continue

            if item in ".,!?;:" or item in JA_PUNCT:
                mapped_p = item
                if target_lang == "ja":
                    mapped_p = {"." : "。", "," : "、", "?" : "？", "!" : "！"}.get(item, item)
                elif source_lang == "ja":
                    mapped_p = {"。": ".", "、": ",", "？": "?", "！": "!"}.get(item, item)
                analyzed.append(
                    MorphemeToken(
                        surface=item,
                        root=item,
                        pos="punct",
                        target_lemma=mapped_p,
                        target_romaji=item if mapped_p not in ("。", "、", "？", "！") else {"。": ".", "、": ",", "？": "?", "！": "!"}[mapped_p],
                        is_punct=True,
                    )
                )
                continue

            if _SYMBOL_ONLY_RE.match(item):
                analyzed.append(
                    MorphemeToken(
                        surface=item,
                        root=item,
                        pos="symbol",
                        target_lemma=item,
                        target_romaji=item if target_lang == "ja" else "",
                        unknown=False,
                    )
                )
                continue

            # Japanese particles
            if source_lang == "ja" and item in JA_PARTICLES:
                role = JA_PARTICLES[item]
                target_map = {"to": "to", "in": "in", "of": "of", "and": "and", "also": "also"}.get(role, "")
                analyzed.append(
                    MorphemeToken(
                        surface=item,
                        root=item,
                        affixes=[f"particle({role})"],
                        pos="particle",
                        target_lemma=target_map,
                        unknown=False,
                    )
                )
                continue

            # English auxiliaries & modals (`was`, `were`, `is`, `are`, `kept`, `could`, `would`, `should`, `can`)
            if source_lang == "en" and item in _EN_AUX_ASPECT:
                pending_aspect = _EN_AUX_ASPECT[item]
                analyzed.append(
                    MorphemeToken(
                        surface=item,
                        root=item,
                        aspect=pending_aspect,
                        pos="aux",
                        target_lemma="",
                    )
                )
                continue

            if source_lang == "en" and item in _EN_MODALS:
                mod_aspect, mod_map = _EN_MODALS[item]
                pending_aspect = mod_aspect
                analyzed.append(
                    MorphemeToken(
                        surface=item,
                        root=item,
                        aspect=mod_aspect,
                        pos="modal",
                        target_lemma=mod_map.get(target_lang, ""),
                    )
                )
                continue

            # Romance compound past / progressive auxiliaries (`ai` + past part, `estoy` + gerund)
            if source_lang == "fr" and item in ("ai", "as", "a", "avons", "avez", "ont", "suis", "es", "est"):
                # Keep as verb if standalone, or mark auxiliary if followed by past participle in Stage 5
                pass

            focus_role = "base"
            if source_lang == "en":
                root, affixes, aspect, hit = self._analyze_english_word(item)
            elif source_lang in ("tl", "hil"):
                root, affixes, aspect, focus_role, hit = self._analyze_austronesian_word(item, source_lang)
            elif source_lang in ("fr", "es"):
                root, affixes, aspect, hit = analyze_romance_word(item, source_lang, self._lookup_exact)
            else:
                root, affixes, aspect, hit = analyze_japanese_word(item, self._lookup_exact)

            if pending_aspect and hit is not None and hit.get("pos") == "verb":
                if pending_aspect != "base":
                    aspect = pending_aspect
                pending_aspect = None

            if hit is not None:
                target_val = str(hit.get(target_lang, "")).strip()
                # Japanese intentionally has no articles for "the" / "a"
                if not target_val and target_lang == "ja" and str(hit.get("pos")) == "marker":
                    analyzed.append(
                        MorphemeToken(
                            surface=item,
                            root=root,
                            affixes=affixes,
                            aspect=aspect,
                            focus_role=focus_role,
                            pos="marker",
                            target_lemma="",
                            target_romaji="",
                            gender=str(hit.get("gender", "")),
                            unknown=False,
                        )
                    )
                elif target_val:
                    rom = str(hit.get("ja_romaji", "")).strip() if target_lang == "ja" else ""
                    if target_lang == "ja" and not rom:
                        rom = kana_to_romaji(target_val)
                    resolved_gender = ROMANCE_GENDER_OVERRIDES.get(
                        (target_lang, target_val.lower()),
                        str(hit.get("gender", "")),
                    )
                    analyzed.append(
                        MorphemeToken(
                            surface=item,
                            root=root,
                            affixes=affixes,
                            aspect=aspect,
                            focus_role=focus_role,
                            pos=str(hit.get("pos", "noun")),
                            target_lemma=target_val,
                            target_romaji=rom,
                            gender=resolved_gender,
                            unknown=False,
                        )
                    )
                else:
                    analyzed.append(
                        MorphemeToken(
                            surface=item,
                            root=root,
                            affixes=affixes,
                            aspect=aspect,
                            focus_role=focus_role,
                            pos="unknown",
                            target_lemma=f"{item}[?]",
                            target_romaji=f"{item}[?]" if target_lang == "ja" else "",
                            unknown=True,
                        )
                    )
            else:
                # FTS5 exact fallback before marking `[?]`
                fts_hits = self.db.search_lexicon_fts(root, limit=3)
                exact_fts = next(
                    (
                        r
                        for r in fts_hits
                        if str(r.get(source_lang, "")).lower() == root.lower() and str(r.get(target_lang, "")).strip()
                    ),
                    None,
                )
                if exact_fts is not None:
                    t_val = str(exact_fts[target_lang]).strip()
                    rom = str(exact_fts.get("ja_romaji", "")).strip() if target_lang == "ja" else ""
                    if target_lang == "ja" and not rom:
                        rom = kana_to_romaji(t_val)
                    analyzed.append(
                        MorphemeToken(
                            surface=item,
                            root=root,
                            affixes=affixes,
                            aspect=aspect,
                            focus_role=focus_role,
                            pos=str(exact_fts.get("pos", "noun")),
                            target_lemma=t_val,
                            target_romaji=rom,
                            gender=str(exact_fts.get("gender", "")),
                            unknown=False,
                        )
                    )
                else:
                    analyzed.append(
                        MorphemeToken(
                            surface=item,
                            root=root,
                            affixes=affixes,
                            aspect=aspect,
                            focus_role=focus_role,
                            pos="unknown",
                            target_lemma=f"{item}[?]",
                            target_romaji=f"{item}[?]" if target_lang == "ja" else "",
                            unknown=True,
                        )
                    )

        # Stage 4b: Sparse PPMI Context Sense Disambiguation for polysemous Austronesian roots
        if source_lang in ("tl", "hil") and target_lang in ("en", "tl", "hil"):
            ctx_roots = {t.root.lower() for t in analyzed if not t.is_punct and not t.is_phrase and t.pos != "rel_anchor"}
            has_clause_verb = any(
                t.pos == "verb" and bool(t.affixes)
                for t in analyzed
                if not t.is_punct and not t.is_phrase
            )
            for idx, tok in enumerate(analyzed):
                if tok.is_punct or tok.is_phrase or tok.unknown or tok.pos == "rel_anchor":
                    continue
                prev_surf = analyzed[idx - 1].surface if idx > 0 else ""
                next_surf = analyzed[idx + 1].surface if idx + 1 < len(analyzed) else ""
                prof = disambiguate_sense_ppmi(
                    tok.root,
                    source_lang=source_lang,
                    affixes=tok.affixes,
                    prev_surface=prev_surf,
                    context_roots=ctx_roots - {tok.root.lower()},
                    is_clause_initial=(idx == 0),
                    next_surface=next_surf,
                    has_clause_verb=has_clause_verb,
                )
                if prof is not None:
                    tok.pos = prof.pos
                    tok.target_lemma = getattr(prof, target_lang)
        return analyzed

    # ------------------------------------------------------------------
    # Stage 5: Structural Transfer (VSO <-> SVO, Romance Adj/Gender, SOV <-> SVO)
    # ------------------------------------------------------------------
    @staticmethod
    def _swap_adj_noun_en_to_romance(tokens: list[MorphemeToken], target_lang: LangCode) -> list[MorphemeToken]:
        """Swap `[Adj] [Noun]` -> `[Noun] [Adj]` (keeping French BANGS adjectives pre-nominal)."""
        out: list[MorphemeToken] = []
        i = 0
        n = len(tokens)
        while i < n:
            if (
                i + 1 < n
                and tokens[i].pos == "adjective"
                and tokens[i + 1].pos == "noun"
                and not tokens[i].is_phrase
            ):
                adj, noun = tokens[i], tokens[i + 1]
                # Propagate noun gender to adjective
                adj.gender = noun.gender or adj.gender
                if target_lang == "fr" and adj.target_lemma.lower() in FR_PRENOMINAL_ADJ:
                    out.extend([adj, noun])
                else:
                    out.extend([noun, adj])
                i += 2
            else:
                out.append(tokens[i])
                i += 1
        return out

    @staticmethod
    def _swap_noun_adj_romance_to_en(tokens: list[MorphemeToken]) -> list[MorphemeToken]:
        """Swap Romance `[Noun] [Adj]` -> English `[Adj] [Noun]`."""
        out: list[MorphemeToken] = []
        i = 0
        n = len(tokens)
        while i < n:
            if (
                i + 1 < n
                and tokens[i].pos == "noun"
                and tokens[i + 1].pos == "adjective"
                and not tokens[i].is_phrase
            ):
                out.extend([tokens[i + 1], tokens[i]])
                i += 2
            else:
                out.append(tokens[i])
                i += 1
        return out

    @staticmethod
    def _propagate_romance_gender(tokens: list[MorphemeToken]) -> list[MorphemeToken]:
        """Propagate target noun gender to adjacent determiners/articles and adjectives."""
        n = len(tokens)
        for i, tok in enumerate(tokens):
            if tok.pos == "noun" and tok.gender:
                if i - 1 >= 0 and tokens[i - 1].pos in ("marker", "pronoun", "adjective"):
                    tokens[i - 1].gender = tok.gender
                if i - 2 >= 0 and tokens[i - 1].pos == "adjective" and tokens[i - 2].pos in ("marker", "pronoun"):
                    tokens[i - 2].gender = tok.gender
                if i + 1 < n and tokens[i + 1].pos == "adjective":
                    tokens[i + 1].gender = tok.gender
        return tokens

    def _stage5_transfer(
        self,
        tokens: list[MorphemeToken],
        source_lang: LangCode,
        target_lang: LangCode,
    ) -> tuple[list[MorphemeToken], str]:
        # Keep `aux` when `en -> tl/hil` so Permutation Matrix handles `did not` / `do not` / `will not`
        if source_lang == "en" and target_lang in ("tl", "hil"):
            active = list(tokens)
        else:
            active = [t for t in tokens if not (t.pos == "aux" and target_lang != "en")]
        if source_lang == target_lang:
            return active, "identity"

        trailing_punct: list[MorphemeToken] = []
        while active and active[-1].is_punct:
            trailing_punct.insert(0, active.pop())

        # 1. English SVO -> Austronesian VSO (Matrix Permutation: auxiliaries, modals, negations, pred-adj, existentials)
        if source_lang == "en" and target_lang in ("tl", "hil"):
            reordered_a, rule_a = permute_english_to_austronesian(active, target_lang, MorphemeToken)
            cleaned_a = [t for t in reordered_a if t.pos not in ("aux", "modal")]
            return cleaned_a + trailing_punct, rule_a

        # 2. Austronesian VSO/VOS -> English SVO (Viterbi Role Tagging + Matrix Permutation)
        if source_lang in ("tl", "hil") and target_lang == "en":
            reordered_e, rule_e = permute_austronesian_to_english(active, MorphemeToken, self.role_tagger)
            return reordered_e + trailing_punct, rule_e

        # 3. TL <-> HIL direct Austronesian (direct cognate, affix & enclitic cluster transfer)
        if source_lang in ("tl", "hil") and target_lang in ("tl", "hil"):
            reordered_d, rule_d = transfer_direct_tl_hil(active, source_lang, target_lang)
            return reordered_d + trailing_punct, rule_d

        # 4. Direct Romance `fr <-> es` (gender agreement, post-nominal adj, verb conjugation)
        if source_lang in ("fr", "es") and target_lang in ("fr", "es"):
            # Collapse French compound past (`ai` + `mangé`) or Spanish progressive (`estoy` + `comiendo`)
            merged: list[MorphemeToken] = []
            i = 0
            while i < len(active):
                if (
                    i + 1 < len(active)
                    and active[i].pos == "verb"
                    and active[i + 1].pos == "verb"
                    and active[i + 1].aspect in ("completed", "progressive")
                ):
                    merged.append(active[i + 1])
                    i += 2
                else:
                    merged.append(active[i])
                    i += 1
            # Adjust French BANGS pre-nominal adj <-> Spanish post-nominal adj when helpful
            if source_lang == "fr" and target_lang == "es":
                # Keep natural Romance order; propagate Spanish target noun gender
                pass
            merged = self._propagate_romance_gender(merged)
            return merged + trailing_punct, "Romance-direct(FR<->ES)"

        # 5. English -> Romance (`en -> fr` / `en -> es`)
        if source_lang == "en" and target_lang in ("fr", "es"):
            swapped = self._swap_adj_noun_en_to_romance(active, target_lang)
            swapped = self._propagate_romance_gender(swapped)
            return swapped + trailing_punct, f"SVO->Romance({target_lang.upper()})"

        # 6. Romance -> English (`fr -> en` / `es -> en`)
        if source_lang in ("fr", "es") and target_lang == "en":
            merged_r: list[MorphemeToken] = []
            i = 0
            while i < len(active):
                if (
                    i + 1 < len(active)
                    and active[i].pos == "verb"
                    and active[i + 1].pos == "verb"
                    and active[i + 1].aspect in ("completed", "progressive")
                ):
                    merged_r.append(active[i + 1])
                    i += 2
                else:
                    merged_r.append(active[i])
                    i += 1
            swapped = self._swap_noun_adj_romance_to_en(merged_r)
            return swapped + trailing_punct, f"Romance->SVO({source_lang.upper()})"

        # 7. English SVO -> Japanese SOV + particles (`は`, `を`, `か`)
        if source_lang == "en" and target_lang == "ja":
            # Drop empty English articles (`the`, `a`)
            ja_core = [t for t in active if not (t.pos == "marker" and not t.target_lemma)]
            is_question = any(p.target_lemma in ("?", "？") for p in trailing_punct)

            if len(ja_core) >= 2 and ja_core[0].root in _SUBJECT_PRONOUNS_EN and ja_core[1].pos == "verb":
                subj = ja_core[0]
                verb = ja_core[1]
                obj = ja_core[2:]
                reordered_ja: list[MorphemeToken] = [
                    subj,
                    MorphemeToken(surface="は", root="は", affixes=["particle(topic)"], pos="particle", target_lemma="は", target_romaji="wa"),
                ]
                if obj:
                    # Handle preposition before location (e.g. `to school` -> `学校 に`)
                    if len(obj) >= 2 and obj[0].root in ("to", "in", "at", "with"):
                        prep = obj[0]
                        reordered_ja.extend(obj[1:])
                        reordered_ja.append(
                            MorphemeToken(
                                surface=prep.target_lemma,
                                root=prep.target_lemma,
                                affixes=[f"particle({prep.root})"],
                                pos="particle",
                                target_lemma=prep.target_lemma,
                                target_romaji=prep.target_romaji or kana_to_romaji(prep.target_lemma),
                            )
                        )
                    elif all(
                        (t.pos in ("adverb", "symbol")) or (t.root.lower() in _JA_TIME_ADVERBIAL_ROOTS)
                        for t in obj
                    ):
                        # Temporal/place adverbs (e.g. `I walk today`) do NOT take direct-object particle `を`
                        reordered_ja.extend(obj)
                    else:
                        reordered_ja.extend(obj)
                        reordered_ja.append(
                            MorphemeToken(surface="を", root="を", affixes=["particle(object)"], pos="particle", target_lemma="を", target_romaji="o")
                        )
                reordered_ja.append(verb)
                if is_question:
                    reordered_ja.append(
                        MorphemeToken(surface="か", root="か", affixes=["particle(question)"], pos="particle", target_lemma="か", target_romaji="ka")
                    )
                return reordered_ja + trailing_punct, "SVO->SOV(JA)"
            return ja_core + trailing_punct, "linear(JA)"

        # 8. Japanese SOV -> English SVO
        if source_lang == "ja" and target_lang == "en":
            has_ka = any(t.surface == "か" for t in active)
            # Find subject before `は`/`が`, verb at end, object in middle (stripping `を`)
            topic_idx = next((i for i, t in enumerate(active) if t.pos == "particle" and t.surface in ("は", "が")), -1)
            verb_idx = next((i for i in range(len(active) - 1, -1, -1) if active[i].pos == "verb"), -1)
            if topic_idx >= 0 and verb_idx > topic_idx:
                subj_part = active[:topic_idx]
                mid_part = active[topic_idx + 1 : verb_idx]
                verb_tok = active[verb_idx]
                post_verb = active[verb_idx + 1 :]
                # Preserve post-verb negation (`ない` / `ません`) instead of dropping it
                if any(t.surface in ("ない", "ません") or t.root == "ない" for t in post_verb):
                    verb_tok.aspect = "completed_negative" if verb_tok.aspect == "completed" else "negative"
                extra_post = [
                    t
                    for t in post_verb
                    if t.surface not in ("ない", "ません", "か") and not (t.pos == "particle" and not t.target_lemma)
                ]
                # Remove `を` particle and move postpositions (`に`/`で`) in front of their noun
                cleaned_obj: list[MorphemeToken] = []
                for tok in mid_part:
                    if tok.pos == "particle" and tok.surface in ("を", "か"):
                        continue
                    if tok.pos == "particle" and tok.surface in ("に", "で", "へ") and cleaned_obj:
                        noun_prev = cleaned_obj.pop()
                        cleaned_obj.extend([tok, noun_prev])
                    else:
                        cleaned_obj.append(tok)
                reordered_en = [*subj_part, verb_tok, *cleaned_obj, *extra_post]
                if has_ka and not any(p.target_lemma == "?" for p in trailing_punct):
                    trailing_punct.append(MorphemeToken(surface="?", root="?", pos="punct", target_lemma="?", is_punct=True))
                return reordered_en + trailing_punct, "SOV->SVO(JA)"
            cleaned_lin = [t for t in active if not (t.pos == "particle" and not t.target_lemma)]
            return cleaned_lin + trailing_punct, "linear(JA)"

        return active + trailing_punct, "linear"

    # ------------------------------------------------------------------
    # Stage 6: Target Realizer (EN, TL, HIL, FR, ES, JA + Romaji)
    # ------------------------------------------------------------------
    @staticmethod
    def _inflect_english_verb(lemma: str, aspect: str, subject_root: str) -> str:
        if aspect == "negative":
            aux = "does not" if subject_root in ("he", "she", "it") else "do not"
            return f"{aux} {lemma}"
        if aspect == "completed_negative":
            return f"did not {lemma}"
        if aspect == "progressive_negative":
            be = "am" if subject_root == "i" else ("are" if subject_root in ("you", "we", "they") else "is")
            ing = f"{lemma[:-1]}ing" if (lemma.endswith("e") and not lemma.endswith("ee")) else f"{lemma}ing"
            return f"{be} not {ing}"
        if aspect == "contemplative_negative":
            return f"will not {lemma}"
        if aspect == "imperative_negative":
            return f"do not {lemma}"
        if aspect == "progressive":
            be = "am" if subject_root == "i" else ("are" if subject_root in ("you", "we", "they") else "is")
            ing = f"{lemma[:-1]}ing" if (lemma.endswith("e") and not lemma.endswith("ee")) else f"{lemma}ing"
            return f"{be} {ing}"
        if aspect == "completed":
            if lemma in _EN_TO_PAST:
                return _EN_TO_PAST[lemma]
            return f"{lemma}d" if lemma.endswith("e") else f"{lemma}ed"
        if aspect == "contemplative":
            return f"will {lemma}"
        if subject_root in ("he", "she", "it") and lemma not in ("can", "will", "must", "should", "would"):
            if lemma == "have":
                return "has"
            if lemma.endswith(("ch", "sh", "s", "x", "z", "o")):
                return f"{lemma}es"
            if len(lemma) >= 3 and lemma.endswith("y") and lemma[-2] not in "aeiou":
                return f"{lemma[:-1]}ies"
            return f"{lemma}s"
        return lemma

    @staticmethod
    def _first_cv_redup(lemma: str) -> str:
        """Compute Tagalog CV-reduplicant, handling consonant clusters (`trabaho -> ta`, `plano -> pa`, `ngiti -> ngi`)."""
        low = lemma.lower()
        if not low:
            return ""
        vowels = "aeiou"
        if low[0] in vowels:
            return low[0]
        if low.startswith("ng") and len(low) >= 3 and low[2] in vowels:
            return low[:3]
        for ch in low[1:]:
            if ch in vowels:
                return low[0] + ch
        return low[:2]

    @staticmethod
    def _inflect_austronesian_verb(
        lemma: str,
        aspect: str,
        target_lang: LangCode,
        focus_role: str = "actor",
    ) -> str:
        if not lemma or " " in lemma:
            return lemma
        low = lemma.lower()
        # Stative / pseudo-verbs (e.g. gusto, mahal, kailangan, may) do not take nag-/naga- in base aspect
        if aspect == "base" and low in _AUSTRO_STATIVE_VERBS:
            return lemma
        starts_vowel = low[0] in "aeiou"
        first_cv = OfflineTranslator._first_cv_redup(lemma)

        # Patient-focus direct realization (`gin-` / `gina-` / `-on` in HIL; `<in>` / `-in` in TL)
        if focus_role == "patient":
            if target_lang == "hil":
                if aspect == "progressive":
                    return f"gina{lemma}"
                if aspect == "completed":
                    return f"gin{lemma}"
                if aspect == "contemplative":
                    return f"{lemma}hon" if low[-1] in "aeiou" else f"{lemma}on"
                return f"gina{lemma}"
            if target_lang == "tl":
                if aspect == "progressive":
                    return f"{lemma[0]}in{first_cv[1:]}{lemma}" if not starts_vowel else f"ini{lemma}"
                if aspect == "completed":
                    return f"{lemma[0]}in{lemma[1:]}" if not starts_vowel else f"in{lemma}"
                if aspect == "contemplative":
                    return f"{lemma}hin" if low[-1] in "aeiou" else f"{lemma}in"
                return f"{lemma}in"

        if target_lang == "tl":
            if starts_vowel:
                if aspect == "completed":
                    return f"nag-{lemma}"
                if aspect == "contemplative":
                    return f"mag-{lemma[0]}{lemma}"
                return f"nag-{lemma[0]}{lemma}"
            if aspect == "progressive":
                return f"nag{first_cv}{lemma}"
            if aspect == "completed":
                return f"nag{lemma}"
            if aspect == "contemplative":
                return f"mag{first_cv}{lemma}"
            return f"nag{first_cv}{lemma}"
        if aspect == "progressive":
            return f"naga{lemma}"
        if aspect == "completed":
            return f"nag{lemma}"
        if aspect == "contemplative":
            return f"maga{lemma}"
        return f"naga{lemma}"

    @staticmethod
    def _detect_subject_person(tokens: list[MorphemeToken], target_lang: LangCode) -> str:
        for tok in tokens[:2]:
            if tok.pos == "pronoun":
                lem = tok.target_lemma.lower()
                if target_lang == "fr":
                    return FR_SUBJECT_PERSON.get(lem, "1s")
                if target_lang == "es":
                    return ES_SUBJECT_PERSON.get(lem, "1s")
                if target_lang == "en":
                    return EN_SUBJECT_PERSON.get(lem, "1s")
        return "1s"

    def _stage6_realize(
        self,
        tokens: list[MorphemeToken],
        target_lang: LangCode,
        original_capitalized: bool,
    ) -> tuple[str, str]:
        if target_lang == "ja":
            ja_parts: list[str] = []
            rom_parts: list[str] = []
            for tok in tokens:
                if tok.is_punct:
                    ja_parts.append(tok.target_lemma)
                    if rom_parts:
                        rom_parts[-1] = rom_parts[-1] + (tok.target_romaji or tok.target_lemma)
                    else:
                        rom_parts.append(tok.target_romaji or tok.target_lemma)
                    continue
                if tok.pos == "verb" and not tok.unknown and not tok.is_phrase:
                    ja_v, rom_v = realize_japanese_verb(tok.target_lemma, tok.aspect, tok.target_romaji)
                    ja_parts.append(ja_v)
                    rom_parts.append(rom_v)
                else:
                    if tok.target_lemma:
                        ja_parts.append(tok.target_lemma)
                    rom_val = tok.target_romaji or (kana_to_romaji(tok.target_lemma) if tok.target_lemma else "")
                    if rom_val:
                        rom_parts.append(rom_val)
            return "".join(ja_parts), " ".join(rom_parts)

        words: list[str] = []
        subject_root = ""
        person = self._detect_subject_person(tokens, target_lang)

        for idx, tok in enumerate(tokens):
            if tok.is_punct:
                if words:
                    words[-1] = words[-1] + tok.target_lemma
                else:
                    words.append(tok.target_lemma)
                continue

            if tok.pos == "pronoun" and idx <= 1:
                subject_root = tok.target_lemma.lower()

            surface_out = tok.target_lemma
            if not surface_out:
                continue

            if tok.pos == "verb" and not tok.unknown and not tok.is_phrase:
                if target_lang == "en":
                    if tok.aspect == "infinitive":
                        surface_out = f"to {tok.target_lemma}"
                    else:
                        surface_out = self._inflect_english_verb(tok.target_lemma, tok.aspect, subject_root)
                elif target_lang in ("tl", "hil"):
                    surface_out = self._inflect_austronesian_verb(
                        tok.target_lemma,
                        tok.aspect,
                        target_lang,
                        focus_role=tok.focus_role,
                    )
                elif target_lang in ("fr", "es"):
                    surface_out = conjugate_romance_verb(tok.target_lemma, tok.aspect, target_lang, person=person)
            elif tok.pos == "adjective" and not tok.unknown and not tok.is_phrase and target_lang in ("fr", "es"):
                surface_out = inflect_romance_adjective(tok.target_lemma, target_lang, tok.gender)
            elif tok.pos in ("marker", "pronoun") and not tok.unknown and not tok.is_phrase and target_lang in ("fr", "es"):
                next_w = tokens[idx + 1].target_lemma if idx + 1 < len(tokens) else ""
                surface_out = inflect_romance_article(tok.target_lemma, target_lang, tok.gender, next_w)
            elif target_lang == "en" and surface_out == "i":
                surface_out = "I"

            # French elision: `je` + vowel verb -> `j'aime`, `l'` + noun -> `l'eau`
            if target_lang == "fr" and words:
                prev = words[-1].lower()
                if prev == "l'":
                    words[-1] = words[-1] + surface_out
                    continue
                if prev == "je" and surface_out[:1].lower() in "aeiouyhâêîôûéèà":
                    words[-1] = "j'" + surface_out
                    continue

            words.append(surface_out)

        sentence = " ".join(w for w in words if w)
        if sentence and original_capitalized:
            sentence = sentence[0].upper() + sentence[1:]
        return sentence, ""

    # ------------------------------------------------------------------
    # Direct Single-Hop Translation Helper (splits multi-sentence inputs)
    # ------------------------------------------------------------------
    @staticmethod
    def _split_sentences(stripped: str, source_lang: LangCode) -> list[str]:
        if not stripped:
            return []
        splitter = _SENTENCE_SPLIT_JA_RE if source_lang == "ja" else _SENTENCE_SPLIT_LATIN_RE
        parts = [p.strip() for p in splitter.split(stripped) if p.strip()]
        return parts or [stripped]

    def _translate_clause_tokens(
        self,
        clause_tokens: list[str],
        *,
        source_lang: LangCode,
        target_lang: LangCode,
        capitalize: bool,
    ) -> tuple[str, str, list[MorphemeToken], list[str], str]:
        after_phrases, matched_phrases = self._stage2_phrase_match(clause_tokens, source_lang, target_lang)
        morpheme_tokens = self._stage3_and_4_analyze_and_lookup(after_phrases, source_lang, target_lang)
        transferred, transfer_rule = self._stage5_transfer(morpheme_tokens, source_lang, target_lang)
        realized, romaji = self._stage6_realize(transferred, target_lang, capitalize)
        return realized, romaji, morpheme_tokens, matched_phrases, transfer_rule

    def _translate_clause_node(
        self,
        clause: ClauseNode,
        *,
        source_lang: LangCode,
        target_lang: LangCode,
    ) -> tuple[str, list[MorphemeToken], list[str], list[str]]:
        """Recursively translate a ClauseNode and splice any nested `na`/`nga` relative child clauses."""
        c_text, _c_rom, c_morphs, c_phrases, c_rule = self._translate_clause_tokens(
            clause.tokens,
            source_lang=source_lang,
            target_lang=target_lang,
            capitalize=False,
        )
        all_morphs: list[MorphemeToken] = [m for m in c_morphs if m.pos != "rel_anchor"]
        all_phrases = list(c_phrases)
        rules = [c_rule]

        # If a relative predicate-adjective clause has no copula yet (`nga mabug-at gid` -> `that is really heavy`),
        # insert an English copula respecting inherited tense cleanly (`was` if parent is past, else `is`)
        if (
            clause.relation == "relative"
            and target_lang == "en"
            and c_text
            and all_morphs
            and not any(m.pos in ("verb", "aux", "pronoun") for m in all_morphs)
            and any(m.pos == "adjective" for m in all_morphs)
        ):
            cop = "was" if clause.inherited_tense == "completed" else "is"
            if clause.polarity == "negative" and not c_text.startswith("not "):
                c_text = f"{cop} not {c_text}"
            else:
                c_text = f"{cop} {c_text}"

        # Recursively translate and splice nested child relative clauses at their exact `__REL_k__` anchor
        for child_idx, child in enumerate(clause.children):
            ch_text, ch_morphs, ch_phrases, ch_rules = self._translate_clause_node(
                child,
                source_lang=source_lang,
                target_lang=target_lang,
            )
            all_morphs.extend(ch_morphs)
            all_phrases.extend(ch_phrases)
            for r in ch_rules:
                if r not in rules:
                    rules.append(r)
            rel_conn = child.connector_map.get(target_lang, child.relative_linker)
            spliced = f"{rel_conn} {ch_text}".strip() if rel_conn else ch_text
            anchor = f"__REL_{child_idx}__"
            if anchor in c_text:
                c_text = c_text.replace(anchor, spliced)
            elif spliced:
                c_text = f"{c_text} {spliced}".strip()

        return c_text, all_morphs, all_phrases, rules

    def _translate_single_sentence(
        self,
        text: str,
        *,
        source_lang: LangCode,
        target_lang: LangCode,
    ) -> TranslationResult:
        stripped = (text or "").strip()
        original_capitalized = bool(stripped) and (stripped[0].isupper() or source_lang == "ja")

        norm_tokens = self._stage1_normalize(stripped, source_lang)

        # Clause Segmentation Tree for complex multi-clause & nested relative sentences (EN <-> TL <-> HIL)
        if source_lang in ("en", "tl", "hil") and target_lang in ("en", "tl", "hil") and source_lang != target_lang:
            clauses: list[ClauseNode] = segment_clauses(norm_tokens, source_lang)
            has_nested = any(bool(c.children) for c in clauses)
            if len(clauses) > 1 or has_nested or (clauses and clauses[0].connector_tokens):
                out_parts: list[str] = []
                all_morphs: list[MorphemeToken] = []
                all_phrases: list[str] = []
                rules: list[str] = []
                for clause in clauses:
                    c_text, c_morphs, c_phrases, c_rules = self._translate_clause_node(
                        clause,
                        source_lang=source_lang,
                        target_lang=target_lang,
                    )
                    all_morphs.extend(c_morphs)
                    all_phrases.extend(c_phrases)
                    for r in c_rules:
                        if r not in rules:
                            rules.append(r)

                    conn_out = clause.connector_map.get(target_lang, " ".join(clause.connector_tokens))
                    piece = f"{conn_out} {c_text}".strip() if conn_out else c_text
                    if clause.leading_comma and out_parts:
                        out_parts[-1] = out_parts[-1] + ","
                    if piece:
                        out_parts.append(piece)

                realized = " ".join(out_parts).strip()
                if realized and original_capitalized:
                    realized = realized[0].upper() + realized[1:]
                unknown_words = [t.surface for t in all_morphs if t.unknown]
                return TranslationResult(
                    source_lang=source_lang,
                    target_lang=target_lang,
                    source_text=text,
                    translated_text=realized,
                    morphemes=[asdict(m) for m in all_morphs if not m.is_punct],
                    unknown_words=unknown_words,
                    stages={
                        "1_normalized": norm_tokens,
                        "2_matched_phrases": list(dict.fromkeys(all_phrases)),
                        "3_affix_count": sum(1 for m in all_morphs if m.affixes),
                        "4_unknown_count": len(unknown_words),
                        "5_transfer_rule": f"ClauseTree({len(clauses)}:{'+'.join(rules)})",
                        "clauses": [c.to_summary() for c in clauses],
                        "6_realized": realized,
                    },
                    romaji="",
                    used_ai=False,
                )

        realized, romaji, morpheme_tokens, matched_phrases, transfer_rule = self._translate_clause_tokens(
            norm_tokens,
            source_lang=source_lang,
            target_lang=target_lang,
            capitalize=original_capitalized,
        )
        unknown_words = [t.surface for t in morpheme_tokens if t.unknown]

        return TranslationResult(
            source_lang=source_lang,
            target_lang=target_lang,
            source_text=text,
            translated_text=realized,
            morphemes=[asdict(m) for m in morpheme_tokens if not m.is_punct],
            unknown_words=unknown_words,
            stages={
                "1_normalized": norm_tokens,
                "2_matched_phrases": matched_phrases,
                "3_affix_count": sum(1 for m in morpheme_tokens if m.affixes),
                "4_unknown_count": len(unknown_words),
                "5_transfer_rule": transfer_rule,
                "6_realized": realized,
            },
            romaji=romaji,
            used_ai=False,
        )

    def _translate_direct(
        self,
        text: str,
        *,
        source_lang: LangCode,
        target_lang: LangCode,
    ) -> TranslationResult:
        stripped = (text or "").strip()
        sentences = self._split_sentences(stripped, source_lang)
        if len(sentences) <= 1:
            return self._translate_single_sentence(text, source_lang=source_lang, target_lang=target_lang)

        results = [
            self._translate_single_sentence(s, source_lang=source_lang, target_lang=target_lang)
            for s in sentences
        ]
        sep = "" if target_lang == "ja" else " "
        joined_text = sep.join(r.translated_text for r in results if r.translated_text)
        joined_romaji = " ".join(r.romaji for r in results if r.romaji)
        all_morphs = [m for r in results for m in r.morphemes]
        all_unknowns = list(dict.fromkeys(u for r in results for u in r.unknown_words))
        all_norm = [t for r in results for t in r.stages.get("1_normalized", [])]
        all_phrases = list(dict.fromkeys(p for r in results for p in r.stages.get("2_matched_phrases", [])))
        rules = list(dict.fromkeys(str(r.stages.get("5_transfer_rule", "linear")) for r in results))

        return TranslationResult(
            source_lang=source_lang,
            target_lang=target_lang,
            source_text=text,
            translated_text=joined_text,
            morphemes=all_morphs,
            unknown_words=all_unknowns,
            stages={
                "1_normalized": all_norm,
                "2_matched_phrases": all_phrases,
                "3_affix_count": sum(int(r.stages.get("3_affix_count", 0)) for r in results),
                "4_unknown_count": len(all_unknowns),
                "5_transfer_rule": "+".join(rules) if len(rules) > 1 else (rules[0] if rules else "linear"),
                "6_realized": joined_text,
            },
            romaji=joined_romaji,
            used_ai=False,
        )

    # ------------------------------------------------------------------
    # Public Pipeline Entry Point (Family-Direct + English-Pivot)
    # ------------------------------------------------------------------
    def translate(
        self,
        text: str,
        *,
        source_lang: LangCode,
        target_lang: LangCode,
        mode: Literal["matrix", "deep"] = "matrix",
    ) -> TranslationResult:
        """Run the deterministic 6-language RBMT pipeline (default `matrix`), or opt-in `deep` offline MADLAD-400."""
        if source_lang not in SUPPORTED_LANGUAGES or target_lang not in SUPPORTED_LANGUAGES:
            raise ValueError(f"Languages must be one of {SUPPORTED_LANGUAGES}.")
        if mode not in ("matrix", "deep"):
            raise ValueError("Translation mode must be 'matrix' or 'deep'.")

        stripped = (text or "").strip()
        if not stripped:
            return TranslationResult(
                source_lang=source_lang,
                target_lang=target_lang,
                source_text=text,
                translated_text="",
                morphemes=[],
                unknown_words=[],
                stages={"normalized": [], "phrases": [], "transfer": "empty", "mode": mode},
                romaji="",
                used_ai=False,
            )

        # Opt-in Deep Offline mode (`ctranslate2` int8 CPU, 0 GB VRAM, MADLAD-400 from `models/translator/`)
        deep_fallback_hint: str | None = None
        if mode == "deep" and source_lang != target_lang:
            deep_out = self.deep_engine.translate(
                stripped,
                source_lang=source_lang,
                target_lang=target_lang,
            )
            if deep_out is not None and deep_out.get("translated_text"):
                out_text = str(deep_out["translated_text"])
                return TranslationResult(
                    source_lang=source_lang,
                    target_lang=target_lang,
                    source_text=text,
                    translated_text=out_text,
                    morphemes=[],
                    unknown_words=[],
                    stages={
                        "mode": "deep",
                        "engine": "ctranslate2-madlad400-int8-cpu",
                        "model": str(deep_out.get("model_name") or "madlad400"),
                        "device": "cpu",
                        "compute_type": "int8",
                        "vram_gb": 0,
                        "5_transfer_rule": f"DeepOffline({deep_out.get('model_name') or 'MADLAD-400'} int8 CPU)",
                        "6_realized": out_text,
                    },
                    romaji=str(deep_out.get("romaji") or ""),
                    used_ai=False,
                )
            deep_fallback_hint = str(self.deep_engine.get_status().get("setup_hint") or "")

        def _attach_mode_meta(res: TranslationResult) -> TranslationResult:
            if deep_fallback_hint is not None:
                res.stages["mode"] = "matrix_fallback"
                res.stages["requested_mode"] = "deep"
                res.stages["deep_available"] = False
                res.stages["deep_fallback_hint"] = deep_fallback_hint
            else:
                res.stages["mode"] = "matrix"
            return res

        if source_lang == target_lang or (source_lang, target_lang) in _DIRECT_PAIRS:
            return _attach_mode_meta(self._translate_direct(text, source_lang=source_lang, target_lang=target_lang))

        # Cross-family pair: try direct Stage 2 full-phrase match first (e.g. `Maayong aga` -> `おはようございます`)
        norm_tokens = self._stage1_normalize(stripped, source_lang)
        after_phrases, matched_phrases = self._stage2_phrase_match(norm_tokens, source_lang, target_lang)
        non_punct = [x for x in after_phrases if not (isinstance(x, str) and (x in ".,!?;:" or x in JA_PUNCT))]
        if matched_phrases and non_punct and all(isinstance(x, MorphemeToken) for x in non_punct):
            return _attach_mode_meta(self._translate_direct(text, source_lang=source_lang, target_lang=target_lang))

        # Otherwise pivot cleanly through English: source -> en -> target
        step1 = self._translate_direct(text, source_lang=source_lang, target_lang="en")
        step2 = self._translate_direct(step1.translated_text, source_lang="en", target_lang=target_lang)

        # Preserve unknown words from both stages without duplicates
        all_unknowns = list(dict.fromkeys([*step1.unknown_words, *step2.unknown_words]))
        rule1 = step1.stages.get("5_transfer_rule", "linear")
        rule2 = step2.stages.get("5_transfer_rule", "linear")

        return _attach_mode_meta(
            TranslationResult(
                source_lang=source_lang,
                target_lang=target_lang,
                source_text=text,
                translated_text=step2.translated_text,
                morphemes=step1.morphemes,
                unknown_words=all_unknowns,
                stages={
                    "1_normalized": step1.stages.get("1_normalized", []),
                    "2_matched_phrases": list(
                        dict.fromkeys([*step1.stages.get("2_matched_phrases", []), *step2.stages.get("2_matched_phrases", [])])
                    ),
                    "3_affix_count": int(step1.stages.get("3_affix_count", 0)) + int(step2.stages.get("3_affix_count", 0)),
                    "4_unknown_count": len(all_unknowns),
                    "5_transfer_rule": f"pivot({rule1} -> en -> {rule2})",
                    "pivot_en": step1.translated_text,
                    "6_realized": step2.translated_text,
                },
                romaji=step2.romaji,
                used_ai=False,
            )
        )

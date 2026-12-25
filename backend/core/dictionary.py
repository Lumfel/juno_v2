"""Authoritative Offline Multilingual Dictionary (`data/dictionary.db`, SQLite WAL + FTS5).

100% offline, zero AI, zero generational slang or era label clutter:
- Covers English (`en`), Hiligaynon (`hil`), Tagalog (`tl`), and Spanish (`es`).
- Morphological lemmatization (`running -> run`, `studies -> study`,
  `naglakat -> lakat`, `kumakain -> kain`, `hablando -> hablar`).
- Fast prefix & fuzzy SQLite FTS5 search returning clean fields only:
  `word`, `phonetic`, `part_of_speech`, `definitions`, `synonyms`, `antonyms`,
  `examples`, `cross_links`.
- Bulk offline pack importer supporting CSV, JSONL, Wiktionary Kaikki JSONL,
  and WordNet TSV (50,000+ rows in seconds inside one transaction).
- Every SQLite connection is explicitly closed in `try/finally`.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, BinaryIO, Callable, Iterable, Iterator, TextIO

from .dictionary_lexicon import build_seed_dictionary_rows
from .english_vocab import IRREGULAR_LEMMAS

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DICTIONARY_DB_PATH = ROOT_DIR / "data" / "dictionary.db"

DICTIONARY_LANGS: tuple[str, ...] = ("en", "hil", "tl", "es")
SEED_VERSION = "2026.07.phase3.clean.1"

_FTS_TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ÿñÑ'-]+")
_VOWELS = set("aeiouAEIOU")

# Austronesian (Tagalog / Hiligaynon) prefixes ordered longest-first
_AUSTRONESIAN_PREFIXES: tuple[str, ...] = (
    "pinag",
    "pinaka",
    "nakapag",
    "makapag",
    "napaka",
    "nagpa",
    "magpa",
    "ginpa",
    "ipag",
    "naga",
    "maga",
    "gina",
    "naka",
    "maka",
    "paki",
    "pang",
    "nang",
    "mang",
    "nag",
    "mag",
    "gin",
    "pag",
    "pam",
    "pan",
    "nam",
    "nan",
    "mam",
    "man",
    "ipa",
    "na",
    "ma",
    "ka",
    "pa",
    "ni",
    "um",
    "in",
    "i",
)

_AUSTRONESIAN_SUFFIXES: tuple[str, ...] = (
    "han",
    "hin",
    "hon",
    "nan",
    "an",
    "in",
    "on",
)


def _strip_cv_reduplication(stem: str) -> list[str]:
    """Strip Tagalog/Hiligaynon CV- or V- reduplication (e.g., `kakain -> kain`, `aaral -> aral`)."""
    out: list[str] = []
    if len(stem) >= 4:
        # Vowel reduplication: aaral -> aral, iinom -> inom
        if stem[0] == stem[1] and stem[0] in _VOWELS:
            out.append(stem[1:])
        # CV reduplication: babasa -> basa, kakain -> kain, lalakad -> lakad
        if stem[0] not in _VOWELS and stem[1] in _VOWELS and stem[2:4] == stem[0:2]:
            out.append(stem[2:])
        # Two-char + vowel assimilation: tutulog -> tulog, susulat -> sulat
        if len(stem) >= 5 and stem[0] not in _VOWELS and stem[1] in _VOWELS and stem[2] == stem[0]:
            out.append(stem[2:])
        # Partial CVC reduplication: maglalakad -> lakad (after prefix strip)
        if len(stem) >= 6 and stem[:3] == stem[3:6]:
            out.append(stem[3:])
    return out


def _lemmatize_english(low: str) -> list[str]:
    cands: list[str] = []
    if low in IRREGULAR_LEMMAS:
        cands.append(IRREGULAR_LEMMAS[low])

    if low.endswith("'s") and len(low) > 2:
        cands.append(low[:-2])

    if len(low) > 4:
        if low.endswith("ies"):
            cands.append(low[:-3] + "y")
        if low.endswith("ied"):
            cands.append(low[:-3] + "y")
        if low.endswith("ier"):
            cands.append(low[:-3] + "y")
        if low.endswith("iest"):
            cands.append(low[:-4] + "y")
        if low.endswith("ily"):
            cands.append(low[:-3] + "y")
        if low.endswith("ing"):
            base = low[:-3]
            cands.append(base)
            cands.append(base + "e")
            if len(base) >= 3 and base[-1] == base[-2] and base[-1] not in _VOWELS:
                cands.append(base[:-1])
            if base.endswith("y") and len(base) >= 2:
                cands.append(base[:-1] + "ie")
        if low.endswith("ed"):
            base = low[:-2]
            cands.append(base)
            cands.append(low[:-1])
            if len(base) >= 3 and base[-1] == base[-2] and base[-1] not in _VOWELS:
                cands.append(base[:-1])
        if low.endswith("es"):
            cands.append(low[:-2])
            cands.append(low[:-1])
        if low.endswith("er") and len(low) > 4:
            base = low[:-2]
            cands.append(base)
            cands.append(low[:-1])
            if len(base) >= 3 and base[-1] == base[-2]:
                cands.append(base[:-1])
        if low.endswith("est") and len(low) > 5:
            base = low[:-3]
            cands.append(base)
            cands.append(low[:-2])
            if len(base) >= 3 and base[-1] == base[-2]:
                cands.append(base[:-1])
        if low.endswith("ly") and len(low) > 4:
            cands.append(low[:-2])
            cands.append(low[:-2] + "e")
        if low.endswith("ness") and len(low) > 6:
            cands.append(low[:-4])
        if low.endswith("ment") and len(low) > 6:
            cands.append(low[:-4])
    if low.endswith("s") and len(low) > 3 and not low.endswith(("ss", "us", "is")):
        cands.append(low[:-1])
    return cands


def _lemmatize_austronesian(low: str) -> list[str]:
    """Generate candidate Tagalog/Hiligaynon roots from inflected forms."""
    cands: list[str] = []
    seeds = [low]

    # 1. Strip hyphenated prefixes first (`nag-aaral -> aaral -> aral`, `nag-inom -> inom`)
    if "-" in low:
        after = low.split("-", 1)[1]
        if len(after) >= 2:
            seeds.append(after)
            seeds.extend(_strip_cv_reduplication(after))

    # 2. Strip infixes `-um-` and `-in-` after initial consonant cluster (`kumakain -> kakain -> kain`, `sumulat -> sulat`)
    for inf in ("um", "in"):
        if len(low) >= 5 and low[0] not in _VOWELS and low[1:3] == inf:
            stripped = low[0] + low[3:]
            seeds.append(stripped)
            seeds.extend(_strip_cv_reduplication(stripped))
        elif len(low) >= 6 and low[0] not in _VOWELS and low[1] not in _VOWELS and low[2:4] == inf:
            stripped = low[:2] + low[4:]
            seeds.append(stripped)
            seeds.extend(_strip_cv_reduplication(stripped))

    # 3. Strip prefixes + CV reduplication
    for pref in _AUSTRONESIAN_PREFIXES:
        if low.startswith(pref) and len(low) - len(pref) >= 3:
            rest = low[len(pref) :].lstrip("-")
            if len(rest) >= 3:
                seeds.append(rest)
                seeds.extend(_strip_cv_reduplication(rest))
                # Nasal assimilation (e.g., pang+b -> pam, pang+k -> pang)
                if pref in ("pam", "nam", "mam"):
                    seeds.append("p" + rest)
                    seeds.append("b" + rest)
                elif pref in ("pan", "nan", "man"):
                    seeds.append("t" + rest)
                    seeds.append("d" + rest)
                    seeds.append("s" + rest)
                elif pref in ("pang", "nang", "mang"):
                    seeds.append("k" + rest)

    # 4. Also apply CV reduplication directly on input
    seeds.extend(_strip_cv_reduplication(low))

    # 5. Strip suffixes & circumfixes on every seed
    for s in list(dict.fromkeys(seeds)):
        cands.append(s)
        for suf in _AUSTRONESIAN_SUFFIXES:
            if s.endswith(suf) and len(s) - len(suf) >= 3:
                stem = s[: -len(suf)]
                cands.append(stem)
                cands.extend(_strip_cv_reduplication(stem))
                # Restore d/r or o/u alternations (`basahin -> basa`, `tulungan -> tulong`, `kaonon -> kaon`)
                if stem.endswith("u") and len(stem) >= 3:
                    cands.append(stem[:-1] + "o")
                if stem.endswith("r") and len(stem) >= 3:
                    cands.append(stem[:-1] + "d")
    return cands


def _lemmatize_spanish(low: str) -> list[str]:
    cands: list[str] = []
    if len(low) > 5:
        if low.endswith("ando"):
            cands.append(low[:-4] + "ar")
        elif low.endswith("iendo"):
            cands.append(low[:-5] + "er")
            cands.append(low[:-5] + "ir")
        elif low.endswith(("ado", "ada", "ados", "adas")):
            stem = re.sub(r"ad[oa]s?$", "", low)
            if len(stem) >= 2:
                cands.append(stem + "ar")
        elif low.endswith(("ido", "ida", "idos", "idas")):
            stem = re.sub(r"id[oa]s?$", "", low)
            if len(stem) >= 2:
                cands.append(stem + "er")
                cands.append(stem + "ir")
    if low.endswith("ces") and len(low) > 4:
        cands.append(low[:-3] + "z")
    if low.endswith("es") and len(low) > 4:
        cands.append(low[:-2])
    if low.endswith("s") and len(low) > 3:
        cands.append(low[:-1])
    if low.endswith("a") and len(low) > 3:
        cands.append(low[:-1] + "o")
    return cands


def lemmatize_word(word: str, lang: str = "all") -> list[str]:
    """Return ordered unique candidate headwords (surface form first, then morphological lemmas)."""
    clean = (word or "").strip().lower()
    if not clean:
        return []

    lang_norm = (lang or "all").strip().lower()
    raw: list[str] = [clean]

    if lang_norm in ("all", "en"):
        raw.extend(_lemmatize_english(clean))
    if lang_norm in ("all", "tl", "hil"):
        raw.extend(_lemmatize_austronesian(clean))
    if lang_norm in ("all", "es"):
        raw.extend(_lemmatize_spanish(clean))

    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        val = item.strip().lower()
        if len(val) >= 2 and val not in seen:
            seen.add(val)
            out.append(val)
    return out


def _safe_fts_query(query: str) -> str:
    tokens = [t.replace('"', "") for t in _FTS_TOKEN_RE.findall(query or "") if t]
    if not tokens:
        return ""
    return " ".join(f'"{t}"*' for t in tokens[:6])


def _damerau_levenshtein(a: str, b: str, max_dist: int = 2) -> int:
    if abs(len(a) - len(b)) > max_dist:
        return max_dist + 1
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        row_min = max_dist + 1
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            val = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                val = min(val, d[i - 2][j - 2] + 1)
            d[i][j] = val
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
    return d[la][lb]


def _parse_str_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        out: list[str] = []
        for item in raw:
            if isinstance(item, dict):
                w = str(item.get("word") or item.get("text") or "").strip()
                if w:
                    out.append(w)
            else:
                s = str(item).strip()
                if s:
                    out.append(s)
        return list(dict.fromkeys(out))
    text = str(raw).strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return _parse_str_list(parsed)
        except json.JSONDecodeError:
            pass
    parts = re.split(r"[;|,]", text)
    return list(dict.fromkeys(p.strip() for p in parts if p.strip()))


def _parse_definitions_list(raw_defs: Any, raw_single: Any = None) -> list[str]:
    out: list[str] = []
    if isinstance(raw_defs, list):
        for d in raw_defs:
            s = str(d).strip()
            if s:
                out.append(s)
    elif isinstance(raw_defs, str) and raw_defs.strip():
        txt = raw_defs.strip()
        if txt.startswith("["):
            try:
                parsed = json.loads(txt)
                if isinstance(parsed, list):
                    out.extend(str(x).strip() for x in parsed if str(x).strip())
            except json.JSONDecodeError:
                out.append(txt)
        else:
            out.extend(p.strip() for p in txt.split("||") if p.strip())
    if raw_single is not None:
        s = str(raw_single).strip()
        if s and s not in out:
            out.append(s)
    return list(dict.fromkeys(out))


def _parse_cross_links(raw: Any) -> dict[str, str]:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return {
            str(k).strip().lower(): str(v).strip()
            for k, v in raw.items()
            if str(k).strip().lower() in DICTIONARY_LANGS and str(v).strip()
        }
    text = str(raw).strip()
    if not text:
        return {}
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return _parse_cross_links(parsed)
        except json.JSONDecodeError:
            pass
    out: dict[str, str] = {}
    for pair in re.split(r"[;|,]", text):
        if ":" in pair:
            k, v = pair.split(":", 1)
            kl = k.strip().lower()
            if kl in DICTIONARY_LANGS and v.strip():
                out[kl] = v.strip()
    return out


_KAIKKI_LANG_MAP: dict[str, str] = {
    "en": "en",
    "eng": "en",
    "english": "en",
    "tl": "tl",
    "tgl": "tl",
    "fil": "tl",
    "tagalog": "tl",
    "filipino": "tl",
    "hil": "hil",
    "hiligaynon": "hil",
    "es": "es",
    "spa": "es",
    "spanish": "es",
}

_WN_POS_MAP: dict[str, str] = {
    "n": "noun",
    "v": "verb",
    "a": "adjective",
    "s": "adjective",
    "r": "adverb",
    "noun": "noun",
    "verb": "verb",
    "adj": "adjective",
    "adjective": "adjective",
    "adv": "adverb",
    "adverb": "adverb",
    "prep": "preposition",
    "conj": "conjunction",
    "pron": "pronoun",
    "interj": "interjection",
    "phrase": "phrase",
}


_WORDNET_DATA_EXTS = {".noun", ".verb", ".adj", ".adv"}
SUPPORTED_PACK_SUFFIXES = (
    ".jsonl.gz",
    ".ndjson.gz",
    ".csv.gz",
    ".tsv.gz",
    ".jsonl",
    ".ndjson",
    ".csv",
    ".tsv",
)


def detect_pack_format(filename: str) -> tuple[str, bool]:
    """Return `(format_kind, is_gzip)` where format_kind is 'csv' | 'tsv' | 'jsonl' | 'wordnet_data'."""
    name = Path(filename or "").name.lower()
    is_gz = name.endswith(".gz")
    stem_name = name[:-3] if is_gz else name
    if stem_name.endswith(".csv"):
        return "csv", is_gz
    if stem_name.endswith(".tsv"):
        return "tsv", is_gz
    if stem_name.endswith((".jsonl", ".ndjson")):
        return "jsonl", is_gz
    if stem_name.startswith("data.") and Path(stem_name).suffix in _WORDNET_DATA_EXTS:
        return "wordnet_data", is_gz
    raise ValueError(
        "Unsupported dictionary pack format. Supported: .jsonl, .jsonl.gz, .ndjson, .csv, .csv.gz, .tsv, .tsv.gz, or WordNet data.noun/verb/adj/adv."
    )


def _prefix_upper_bound(prefix: str) -> str:
    """Return the exclusive upper bound string for a B-tree prefix range scan (`word_lower >= p AND word_lower < upper`)."""
    if not prefix:
        return "\uffff"
    return prefix[:-1] + chr(ord(prefix[-1]) + 1)


def _fts_word_prefix_query(query: str) -> str:
    tokens = [t.replace('"', "") for t in _FTS_TOKEN_RE.findall(query or "") if t]
    if not tokens:
        return ""
    return " ".join(f'word : "{t}"*' for t in tokens[:6])


def _fts_cross_link_query(term: str) -> str:
    tokens = [t.replace('"', "") for t in _FTS_TOKEN_RE.findall(term or "") if t]
    if not tokens:
        return ""
    if len(tokens) == 1:
        return f'cross_links_json : "{tokens[0]}"'
    phrase = " ".join(tokens[:6])
    return f'cross_links_json : "{phrase}"'


def _parse_wordnet_data_line(line: str, default_lang: str = "en") -> list[dict[str, Any]]:
    """Parse one Princeton WordNet `data.noun/verb/adj/adv` synset line into normalized record dicts."""
    stripped = line.strip()
    if not stripped or stripped[0] == " " or not stripped[0].isdigit() or "|" not in stripped:
        return []
    meta_part, gloss_part = stripped.split("|", 1)
    tokens = meta_part.split()
    if len(tokens) < 6:
        return []
    ss_type = tokens[2].lower()
    pos = _WN_POS_MAP.get(ss_type, "noun")
    try:
        w_cnt = int(tokens[3], 16)
    except ValueError:
        return []
    words: list[str] = []
    idx = 4
    for _ in range(w_cnt):
        if idx >= len(tokens):
            break
        raw_w = tokens[idx].replace("_", " ").strip()
        # Strip WordNet syntactic markers like `(a)`, `(p)`, `(ip)`
        raw_w = re.sub(r"\([a-z]+\)$", "", raw_w).strip()
        if raw_w:
            words.append(raw_w)
        idx += 2

    if not words:
        return []

    gloss_clean = gloss_part.strip()
    examples: list[str] = []
    defs: list[str] = []
    for seg in gloss_clean.split(";"):
        s = seg.strip()
        if not s:
            continue
        if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
            examples.append(s.strip('"').strip())
        else:
            defs.append(s)
    if not defs:
        defs = [gloss_clean]

    records: list[dict[str, Any]] = []
    for w in words:
        syns = [other for other in words if other.lower() != w.lower()][:12]
        records.append(
            {
                "word": w,
                "lang": default_lang,
                "part_of_speech": pos,
                "definitions": defs[:8],
                "synonyms": syns,
                "examples": examples[:4],
            }
        )
    return records


_FTS_TRIGGERS_SQL = """
CREATE TRIGGER IF NOT EXISTS dictionary_entries_ai AFTER INSERT ON dictionary_entries BEGIN
    INSERT INTO dictionary_fts(
        rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
    ) VALUES (
        new.id, new.word, new.lang, new.part_of_speech, new.definitions_text, new.synonyms_json, new.examples_json, new.cross_links_json
    );
END;

CREATE TRIGGER IF NOT EXISTS dictionary_entries_ad AFTER DELETE ON dictionary_entries BEGIN
    INSERT INTO dictionary_fts(
        dictionary_fts, rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
    ) VALUES (
        'delete', old.id, old.word, old.lang, old.part_of_speech, old.definitions_text, old.synonyms_json, old.examples_json, old.cross_links_json
    );
END;

CREATE TRIGGER IF NOT EXISTS dictionary_entries_au AFTER UPDATE ON dictionary_entries BEGIN
    INSERT INTO dictionary_fts(
        dictionary_fts, rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
    ) VALUES (
        'delete', old.id, old.word, old.lang, old.part_of_speech, old.definitions_text, old.synonyms_json, old.examples_json, old.cross_links_json
    );
    INSERT INTO dictionary_fts(
        rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
    ) VALUES (
        new.id, new.word, new.lang, new.part_of_speech, new.definitions_text, new.synonyms_json, new.examples_json, new.cross_links_json
    );
END;
"""


def _safe_json_loads(raw: Any, fallback: Any) -> Any:
    if raw is None:
        return fallback
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return fallback


def _merge_pack_tuples(existing: tuple[Any, ...], incoming: tuple[Any, ...]) -> tuple[Any, ...]:
    """Merge two normalized 12-tuples sharing the same `(word_lower, lang, part_of_speech)` key."""
    defs = list(dict.fromkeys([*_safe_json_loads(existing[5], []), *_safe_json_loads(incoming[5], [])]))[:8]
    syns = list(dict.fromkeys([*_safe_json_loads(existing[7], []), *_safe_json_loads(incoming[7], [])]))[:12]
    ants = list(dict.fromkeys([*_safe_json_loads(existing[8], []), *_safe_json_loads(incoming[8], [])]))[:12]
    exs = list(dict.fromkeys([*_safe_json_loads(existing[9], []), *_safe_json_loads(incoming[9], [])]))[:4]
    cross = {**_safe_json_loads(existing[10], {}), **_safe_json_loads(incoming[10], {})}
    phonetic = existing[3] or incoming[3]
    return (
        existing[0],
        existing[1],
        existing[2],
        phonetic,
        existing[4],
        json.dumps(defs, ensure_ascii=False),
        " ".join(defs),
        json.dumps(syns, ensure_ascii=False),
        json.dumps(ants, ensure_ascii=False),
        json.dumps(exs, ensure_ascii=False),
        json.dumps(cross, ensure_ascii=False),
        incoming[11],
    )


# Import safety limits (`RED_TEAM_AUDIT_V3` #1: gzip bomb, oversized line, and definition caps)
MAX_IMPORT_UNCOMPRESSED_BYTES = 64 * 1024 * 1024  # 64 MB max expanded bytes per import
MAX_IMPORT_LINE_CHARS = 64 * 1024  # 64 KB max single line length
MAX_DEFINITION_CHARS = 2000  # 2,000 chars max per definition
MAX_EXAMPLE_CHARS = 500


class _BoundedByteStream(io.RawIOBase):
    """Streaming wrapper that enforces a hard ceiling on total decompressed bytes read."""

    def __init__(self, inner: Any, max_bytes: int = MAX_IMPORT_UNCOMPRESSED_BYTES) -> None:
        self._inner = inner
        self._max_bytes = max(1, int(max_bytes))
        self.bytes_read = 0

    def readable(self) -> bool:
        return True

    def _account(self, n: int) -> None:
        self.bytes_read += n
        if self.bytes_read > self._max_bytes:
            raise ValueError(
                f"Dictionary pack exceeds maximum uncompressed size limit ({max(1, self._max_bytes // (1024 * 1024))} MB)."
            )

    def read(self, size: int = -1) -> bytes:
        remaining = self._max_bytes - self.bytes_read + 1
        req = remaining if (size is None or size < 0) else min(size, remaining)
        chunk = self._inner.read(req)
        if chunk:
            self._account(len(chunk))
        return chunk

    def readinto(self, b: Any) -> int:
        chunk = self.read(len(b))
        n = len(chunk)
        b[:n] = chunk
        return n


class _BoundedLineTextStream:
    """Line-length-bounded text stream proxy compatible with `csv.DictReader` and iteration."""

    def __init__(self, inner: TextIO, max_line_chars: int = MAX_IMPORT_LINE_CHARS) -> None:
        self._inner = inner
        self._max_line_chars = max(128, int(max_line_chars))

    def __iter__(self) -> "_BoundedLineTextStream":
        return self

    def __next__(self) -> str:
        line = self.readline()
        if line == "":
            raise StopIteration
        return line

    def readline(self, size: int = -1) -> str:
        limit = self._max_line_chars + 1
        if size is not None and size > 0:
            limit = min(limit, size)
        line = self._inner.readline(limit)
        if len(line) > self._max_line_chars and not line.endswith("\n"):
            raise ValueError(
                f"Dictionary pack line exceeds maximum length limit ({self._max_line_chars} chars)."
            )
        return line


def _cap_definitions(defs: list[str]) -> list[str]:
    out: list[str] = []
    for d in defs[:8]:
        s = str(d).strip()
        if not s:
            continue
        if len(s) > MAX_DEFINITION_CHARS:
            s = s[:MAX_DEFINITION_CHARS].rstrip()
        if s not in out:
            out.append(s)
    return out


class OfflineDictionary:
    """Authoritative SQLite WAL + FTS5 multilingual dictionary (`data/dictionary.db`)."""

    def __init__(self, db_path: Path | str = DEFAULT_DICTIONARY_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._seed_if_needed()

    def _connect(self, *, isolation_level: str | None = "") -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=isolation_level)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        conn.execute("PRAGMA cache_size=-16000;")
        return conn

    def checkpoint_and_release(self) -> dict[str, Any]:
        """Flush WAL frames (`PRAGMA wal_checkpoint(TRUNCATE)`) and close handles for safe drive eject."""
        conn = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
        try:
            conn.execute("PRAGMA busy_timeout=5000;")
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE);").fetchone()
            return {
                "busy": int(row[0]) if row else 0,
                "log": int(row[1]) if row else 0,
                "checkpointed": int(row[2]) if row else 0,
                "db_path": str(self.db_path),
            }
        except Exception as exc:
            return {"error": str(exc), "db_path": str(self.db_path)}
        finally:
            conn.close()

    @contextmanager
    def _read_conn(self) -> Iterator[sqlite3.Connection]:
        """Lightweight read-only connection (autocommit, zero write pragmas, always closed in finally)."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA query_only=ON;")
            conn.execute("PRAGMA temp_store=MEMORY;")
            yield conn
        finally:
            conn.close()

    @contextmanager
    def _transaction(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = self._connect(isolation_level=None if immediate else "")
        try:
            if immediate:
                conn.execute("BEGIN IMMEDIATE;")
            yield conn
            if immediate:
                if conn.in_transaction:
                    conn.execute("COMMIT;")
            else:
                conn.commit()
        except Exception:
            if immediate:
                if conn.in_transaction:
                    conn.execute("ROLLBACK;")
            else:
                conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            # Detect legacy schema (which had `era` or lacked `phonetic`/`definitions_json`)
            cols = {
                str(r["name"])
                for r in conn.execute("PRAGMA table_info(dictionary_entries)").fetchall()
            }
            preserved_user_rows: list[tuple[Any, ...]] = []
            if cols and ("phonetic" not in cols or "definitions_json" not in cols or "era" in cols):
                # Preserve user/pack entries across clean schema upgrade
                try:
                    for r in conn.execute(
                        "SELECT word, lang, pos, definition, synonyms_json, antonyms_json, "
                        "examples_json, cross_links_json, source "
                        "FROM dictionary_entries WHERE source IN ('user', 'pack')"
                    ).fetchall():
                        word = str(r["word"] or "").strip()
                        lang = str(r["lang"] or "en").strip().lower()
                        defn = str(r["definition"] or "").strip()
                        if word and defn and lang in DICTIONARY_LANGS:
                            pos = str(r["pos"] or "noun").strip().lower() or "noun"
                            preserved_user_rows.append(
                                (
                                    word,
                                    word.lower(),
                                    lang,
                                    "",
                                    pos,
                                    json.dumps([defn], ensure_ascii=False),
                                    defn,
                                    str(r["synonyms_json"] or "[]"),
                                    str(r["antonyms_json"] or "[]"),
                                    str(r["examples_json"] or "[]"),
                                    str(r["cross_links_json"] or "{}"),
                                    str(r["source"] or "user"),
                                )
                            )
                except sqlite3.OperationalError:
                    preserved_user_rows = []
                conn.executescript(
                    """
                    DROP TRIGGER IF EXISTS dictionary_entries_ai;
                    DROP TRIGGER IF EXISTS dictionary_entries_ad;
                    DROP TRIGGER IF EXISTS dictionary_entries_au;
                    DROP TABLE IF EXISTS dictionary_fts;
                    DROP TABLE IF EXISTS dictionary_entries;
                    """
                )

            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS dict_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS dictionary_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    word TEXT NOT NULL,
                    word_lower TEXT NOT NULL,
                    lang TEXT NOT NULL DEFAULT 'en',
                    phonetic TEXT NOT NULL DEFAULT '',
                    part_of_speech TEXT NOT NULL DEFAULT 'noun',
                    definitions_json TEXT NOT NULL DEFAULT '[]',
                    definitions_text TEXT NOT NULL DEFAULT '',
                    synonyms_json TEXT NOT NULL DEFAULT '[]',
                    antonyms_json TEXT NOT NULL DEFAULT '[]',
                    examples_json TEXT NOT NULL DEFAULT '[]',
                    cross_links_json TEXT NOT NULL DEFAULT '{}',
                    source TEXT NOT NULL DEFAULT 'seed',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    UNIQUE(word_lower, lang, part_of_speech)
                );

                CREATE INDEX IF NOT EXISTS idx_dict_word_lower ON dictionary_entries(word_lower);
                CREATE INDEX IF NOT EXISTS idx_dict_lang ON dictionary_entries(lang);
                CREATE INDEX IF NOT EXISTS idx_dict_lang_word_lower ON dictionary_entries(lang, word_lower);
                CREATE INDEX IF NOT EXISTS idx_dict_word_lower_lang ON dictionary_entries(word_lower, lang);

                CREATE VIRTUAL TABLE IF NOT EXISTS dictionary_fts USING fts5(
                    word,
                    lang,
                    part_of_speech,
                    definitions_text,
                    synonyms_json,
                    examples_json,
                    cross_links_json,
                    content='dictionary_entries',
                    content_rowid='id',
                    prefix='2 3'
                );

                CREATE TRIGGER IF NOT EXISTS dictionary_entries_ai AFTER INSERT ON dictionary_entries BEGIN
                    INSERT INTO dictionary_fts(
                        rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
                    ) VALUES (
                        new.id, new.word, new.lang, new.part_of_speech, new.definitions_text, new.synonyms_json, new.examples_json, new.cross_links_json
                    );
                END;

                CREATE TRIGGER IF NOT EXISTS dictionary_entries_ad AFTER DELETE ON dictionary_entries BEGIN
                    INSERT INTO dictionary_fts(
                        dictionary_fts, rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
                    ) VALUES (
                        'delete', old.id, old.word, old.lang, old.part_of_speech, old.definitions_text, old.synonyms_json, old.examples_json, old.cross_links_json
                    );
                END;

                CREATE TRIGGER IF NOT EXISTS dictionary_entries_au AFTER UPDATE ON dictionary_entries BEGIN
                    INSERT INTO dictionary_fts(
                        dictionary_fts, rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
                    ) VALUES (
                        'delete', old.id, old.word, old.lang, old.part_of_speech, old.definitions_text, old.synonyms_json, old.examples_json, old.cross_links_json
                    );
                    INSERT INTO dictionary_fts(
                        rowid, word, lang, part_of_speech, definitions_text, synonyms_json, examples_json, cross_links_json
                    ) VALUES (
                        new.id, new.word, new.lang, new.part_of_speech, new.definitions_text, new.synonyms_json, new.examples_json, new.cross_links_json
                    );
                END;
                """
            )
            if preserved_user_rows:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO dictionary_entries(
                        word, word_lower, lang, phonetic, part_of_speech,
                        definitions_json, definitions_text, synonyms_json, antonyms_json,
                        examples_json, cross_links_json, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    preserved_user_rows,
                )
            conn.commit()
        finally:
            conn.close()

    def _seed_if_needed(self) -> None:
        with self._transaction(immediate=True) as conn:
            row = conn.execute("SELECT value FROM dict_meta WHERE key = 'seed_version'").fetchone()
            if row and row["value"] == SEED_VERSION:
                return

            seed_rows = build_seed_dictionary_rows()
            batch: list[tuple[Any, ...]] = []
            for item in seed_rows:
                defs = item["definitions"]
                batch.append(
                    (
                        item["word"],
                        item["word"].lower(),
                        item["lang"],
                        item["phonetic"],
                        item["part_of_speech"],
                        json.dumps(defs, ensure_ascii=False),
                        " ".join(defs),
                        json.dumps(item["synonyms"], ensure_ascii=False),
                        json.dumps(item["antonyms"], ensure_ascii=False),
                        json.dumps(item["examples"], ensure_ascii=False),
                        json.dumps(item["cross_links"], ensure_ascii=False),
                        item.get("source", "seed"),
                    )
                )

            conn.executemany(
                """
                INSERT INTO dictionary_entries(
                    word, word_lower, lang, phonetic, part_of_speech,
                    definitions_json, definitions_text, synonyms_json, antonyms_json,
                    examples_json, cross_links_json, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(word_lower, lang, part_of_speech) DO UPDATE SET
                    phonetic = CASE WHEN excluded.phonetic != '' THEN excluded.phonetic ELSE dictionary_entries.phonetic END,
                    definitions_json = CASE WHEN dictionary_entries.source = 'seed' THEN excluded.definitions_json ELSE dictionary_entries.definitions_json END,
                    definitions_text = CASE WHEN dictionary_entries.source = 'seed' THEN excluded.definitions_text ELSE dictionary_entries.definitions_text END,
                    synonyms_json = CASE WHEN dictionary_entries.source = 'seed' THEN excluded.synonyms_json ELSE dictionary_entries.synonyms_json END,
                    antonyms_json = CASE WHEN dictionary_entries.source = 'seed' THEN excluded.antonyms_json ELSE dictionary_entries.antonyms_json END,
                    examples_json = CASE WHEN dictionary_entries.source = 'seed' THEN excluded.examples_json ELSE dictionary_entries.examples_json END,
                    cross_links_json = CASE WHEN dictionary_entries.source = 'seed' THEN excluded.cross_links_json ELSE dictionary_entries.cross_links_json END
                """,
                batch,
            )
            conn.execute(
                "INSERT INTO dict_meta(key, value) VALUES ('seed_version', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (SEED_VERSION,),
            )

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        defs = _safe_json_loads(row["definitions_json"] or "[]", [])
        if not isinstance(defs, list):
            defs = [str(defs)] if defs else []
        syns = _safe_json_loads(row["synonyms_json"] or "[]", [])
        ants = _safe_json_loads(row["antonyms_json"] or "[]", [])
        exs = _safe_json_loads(row["examples_json"] or "[]", [])
        cross = _safe_json_loads(row["cross_links_json"] or "{}", {})
        return {
            "id": int(row["id"]),
            "word": str(row["word"]),
            "lang": str(row["lang"]),
            "phonetic": str(row["phonetic"] or ""),
            "part_of_speech": str(row["part_of_speech"] or "noun"),
            "definitions": [str(d) for d in defs if str(d).strip()],
            "synonyms": syns if isinstance(syns, list) else [],
            "antonyms": ants if isinstance(ants, list) else [],
            "examples": exs if isinstance(exs, list) else [],
            "cross_links": cross if isinstance(cross, dict) else {},
            "source": str(row["source"] or "seed"),
        }

    def lookup(self, word: str, *, lang: str = "all") -> dict[str, Any]:
        """Exact word lookup + morphological lemmatization + cross-language & related FTS5 matches."""
        clean = (word or "").strip()
        if not clean:
            return {
                "query": "",
                "resolved_lemma": "",
                "exact": [],
                "cross_matches": [],
                "related": [],
                "used_ai": False,
            }

        low = clean.lower()
        lang_norm = (lang or "all").strip().lower()
        candidates = lemmatize_word(low, lang=lang_norm)
        if not candidates:
            candidates = [low]

        exact: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        resolved_lemma = ""

        with self._read_conn() as conn:
            placeholders = ",".join("?" for _ in candidates)
            # Preserve candidate priority order (surface form first, then best lemma)
            case_parts = " ".join(f"WHEN word_lower = ? THEN {i}" for i in range(len(candidates)))
            params: list[Any] = list(candidates)
            sql = f"SELECT * FROM dictionary_entries WHERE word_lower IN ({placeholders})"
            if lang_norm in DICTIONARY_LANGS:
                sql += " AND lang = ?"
                params.append(lang_norm)
            sql += f" ORDER BY CASE {case_parts} ELSE 999 END, lang, id LIMIT 16"
            params.extend(candidates)

            for r in conn.execute(sql, params).fetchall():
                item = self._row_to_dict(r)
                if item["id"] not in seen_ids:
                    exact.append(item)
                    seen_ids.add(item["id"])

            if exact:
                resolved_lemma = exact[0]["word"].lower()

            # Cross-language links lookup via FTS5 column-targeted index (O(log N), zero full-table LIKE scan)
            cross_matches: list[dict[str, Any]] = []
            match_terms = [low]
            if resolved_lemma and resolved_lemma not in match_terms:
                match_terms.append(resolved_lemma)
            for term in match_terms:
                fts_cross = _fts_cross_link_query(term)
                if not fts_cross:
                    continue
                try:
                    c_rows = conn.execute(
                        "SELECT d.* FROM dictionary_fts f "
                        "JOIN dictionary_entries d ON d.id = f.rowid "
                        "WHERE dictionary_fts MATCH ? LIMIT 24",
                        (fts_cross,),
                    ).fetchall()
                except sqlite3.OperationalError:
                    c_rows = []
                for r in c_rows:
                    item = self._row_to_dict(r)
                    if item["id"] in seen_ids:
                        continue
                    cl_vals = {v.strip().lower() for v in item["cross_links"].values()}
                    if term in cl_vals:
                        cross_matches.append(item)
                        seen_ids.add(item["id"])
                        if len(cross_matches) >= 12:
                            break

            # Related matches: fast B-tree headword prefix first, then high-selectivity FTS5 (never intersecting low-cardinality lang in FTS5)
            related: list[dict[str, Any]] = []
            search_term = (resolved_lemma or clean).lower()
            if len(search_term) >= 2:
                upper = _prefix_upper_bound(search_term)
                if lang_norm in DICTIONARY_LANGS:
                    pref_rows = conn.execute(
                        "SELECT * FROM dictionary_entries "
                        "WHERE lang = ? AND word_lower >= ? AND word_lower < ? "
                        "ORDER BY word_lower ASC LIMIT 12",
                        (lang_norm, search_term, upper),
                    ).fetchall()
                else:
                    pref_rows = conn.execute(
                        "SELECT * FROM dictionary_entries "
                        "WHERE word_lower >= ? AND word_lower < ? "
                        "ORDER BY word_lower ASC, lang ASC LIMIT 12",
                        (search_term, upper),
                    ).fetchall()
                for r in pref_rows:
                    item = self._row_to_dict(r)
                    if item["id"] not in seen_ids:
                        related.append(item)
                        seen_ids.add(item["id"])
                        if len(related) >= 10:
                            break

            if len(related) < 10:
                fts_q = _safe_fts_query(resolved_lemma or clean)
                if fts_q:
                    r_sql = (
                        "SELECT d.* FROM dictionary_fts f "
                        "JOIN dictionary_entries d ON d.id = f.rowid "
                        "WHERE dictionary_fts MATCH ? "
                    )
                    r_params: list[Any] = [fts_q]
                    if lang_norm in DICTIONARY_LANGS:
                        r_sql += "AND d.lang = ? "
                        r_params.append(lang_norm)
                    r_sql += "LIMIT 16"
                    try:
                        for r in conn.execute(r_sql, r_params).fetchall():
                            item = self._row_to_dict(r)
                            if item["id"] not in seen_ids:
                                related.append(item)
                                seen_ids.add(item["id"])
                                if len(related) >= 10:
                                    break
                    except sqlite3.OperationalError:
                        pass

        return {
            "query": clean,
            "resolved_lemma": resolved_lemma,
            "exact": exact,
            "cross_matches": cross_matches,
            "related": related,
            "used_ai": False,
        }

    def search(
        self,
        query: str = "",
        *,
        lang: str = "all",
        limit: int = 40,
    ) -> dict[str, Any]:
        """Fast B-tree prefix, lemmatized, and FTS5 search (<15 ms at 100,000+ rows)."""
        q = (query or "").strip()
        lang_norm = (lang or "all").strip().lower()
        lim = max(1, min(int(limit), 120))

        filters: list[str] = []
        params: list[Any] = []
        if lang_norm in DICTIONARY_LANGS:
            filters.append("d.lang = ?")
            params.append(lang_norm)

        entries: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        with self._read_conn() as conn:
            if q:
                q_low = q.lower()
                where_extra = (" AND " + " AND ".join(filters)) if filters else ""

                # 1. Exact + lemmatized headword matches first (B-tree index seek)
                cands = lemmatize_word(q_low, lang=lang_norm) or [q_low]
                placeholders = ",".join("?" for _ in cands)
                case_parts = " ".join(f"WHEN d.word_lower = ? THEN {i}" for i in range(len(cands)))
                sql_exact = (
                    f"SELECT d.* FROM dictionary_entries d "
                    f"WHERE d.word_lower IN ({placeholders}){where_extra} "
                    f"ORDER BY CASE {case_parts} ELSE 999 END, d.lang, d.id LIMIT ?"
                )
                for r in conn.execute(sql_exact, [*cands, *params, *cands, lim]).fetchall():
                    item = self._row_to_dict(r)
                    if item["id"] not in seen_ids:
                        entries.append(item)
                        seen_ids.add(item["id"])

                # 2. Direct B-tree prefix range scan on word_lower (O(log N + limit), zero temp sort)
                if len(entries) < lim:
                    upper = _prefix_upper_bound(q_low)
                    rem = lim - len(entries) + 8
                    if lang_norm in DICTIONARY_LANGS:
                        sql_pref = (
                            "SELECT d.* FROM dictionary_entries d "
                            "WHERE d.lang = ? AND d.word_lower >= ? AND d.word_lower < ? "
                            "ORDER BY d.word_lower ASC LIMIT ?"
                        )
                        pref_params: list[Any] = [lang_norm, q_low, upper, rem]
                    else:
                        sql_pref = (
                            "SELECT d.* FROM dictionary_entries d "
                            "WHERE d.word_lower >= ? AND d.word_lower < ? "
                            "ORDER BY d.word_lower ASC, d.lang ASC LIMIT ?"
                        )
                        pref_params = [q_low, upper, rem]
                    for r in conn.execute(sql_pref, pref_params).fetchall():
                        item = self._row_to_dict(r)
                        if item["id"] not in seen_ids:
                            entries.append(item)
                            seen_ids.add(item["id"])
                            if len(entries) >= lim:
                                break

                # 3. FTS5 full-text fallback (definitions/synonyms/examples) only if prefix results didn't fill limit
                if len(entries) < lim:
                    fts_q = _safe_fts_query(q)
                    if fts_q:
                        sql_fts = (
                            "SELECT d.* FROM dictionary_fts f "
                            "JOIN dictionary_entries d ON d.id = f.rowid "
                            f"WHERE dictionary_fts MATCH ?{where_extra} "
                            "LIMIT ?"
                        )
                        try:
                            for r in conn.execute(sql_fts, [fts_q, *params, lim * 2]).fetchall():
                                item = self._row_to_dict(r)
                                if item["id"] not in seen_ids:
                                    entries.append(item)
                                    seen_ids.add(item["id"])
                                    if len(entries) >= lim:
                                        break
                        except sqlite3.OperationalError:
                            pass

                # 4. Indexed fuzzy edit-distance fallback on typos (capped B-tree prefix buckets, never full scan)
                if not entries and len(q_low) >= 3 and " " not in q_low:
                    min_len = max(2, len(q_low) - 2)
                    max_len = len(q_low) + 2
                    buckets = [q_low[:1]]
                    if len(q_low) >= 2 and q_low[1] != q_low[0]:
                        buckets.append(q_low[1] + q_low[0])
                    pool_rows: list[sqlite3.Row] = []
                    for pref in buckets:
                        up = _prefix_upper_bound(pref)
                        if lang_norm in DICTIONARY_LANGS:
                            b_rows = conn.execute(
                                "SELECT d.* FROM dictionary_entries d "
                                "WHERE d.lang = ? AND d.word_lower >= ? AND d.word_lower < ? "
                                "AND length(d.word_lower) BETWEEN ? AND ? LIMIT 1200",
                                (lang_norm, pref, up, min_len, max_len),
                            ).fetchall()
                        else:
                            b_rows = conn.execute(
                                "SELECT d.* FROM dictionary_entries d "
                                "WHERE d.word_lower >= ? AND d.word_lower < ? "
                                "AND length(d.word_lower) BETWEEN ? AND ? LIMIT 1200",
                                (pref, up, min_len, max_len),
                            ).fetchall()
                        pool_rows.extend(b_rows)
                    scored: list[tuple[int, int, dict[str, Any]]] = []
                    seen_fuzzy: set[int] = set()
                    for r in pool_rows:
                        rid = int(r["id"])
                        if rid in seen_fuzzy:
                            continue
                        seen_fuzzy.add(rid)
                        w = str(r["word_lower"])
                        dist = _damerau_levenshtein(q_low, w, max_dist=2)
                        if dist <= 2:
                            same_first = 0 if w[:1] == q_low[:1] else 1
                            scored.append((dist, same_first, self._row_to_dict(r)))
                    scored.sort(key=lambda t: (t[0], t[1], t[2]["word"].lower()))
                    entries = [t[2] for t in scored[:lim]]
            else:
                if lang_norm in DICTIONARY_LANGS:
                    sql = (
                        "SELECT d.* FROM dictionary_entries d WHERE d.lang = ? "
                        "ORDER BY d.word_lower ASC, d.id ASC LIMIT ?"
                    )
                    rows = conn.execute(sql, [lang_norm, lim]).fetchall()
                else:
                    sql = (
                        "SELECT d.* FROM dictionary_entries d "
                        "ORDER BY d.word_lower ASC, d.lang ASC LIMIT ?"
                    )
                    rows = conn.execute(sql, [lim]).fetchall()
                entries = [self._row_to_dict(r) for r in rows]

        return {
            "query": q,
            "lang": lang_norm,
            "entries": entries,
            "count": len(entries),
            "used_ai": False,
        }

    def add_entry(
        self,
        *,
        word: str,
        definitions: list[str] | None = None,
        definition: str = "",
        lang: str = "en",
        phonetic: str = "",
        part_of_speech: str = "noun",
        synonyms: list[str] | None = None,
        antonyms: list[str] | None = None,
        examples: list[str] | None = None,
        cross_links: dict[str, str] | None = None,
        source: str = "user",
    ) -> dict[str, Any]:
        """Add or update an entry in `data/dictionary.db`."""
        clean_word = (word or "").strip()
        defs = _parse_definitions_list(definitions, definition)
        if not clean_word or not defs:
            raise ValueError("Both 'word' and at least one definition are required.")

        lang_norm = (lang or "en").strip().lower()
        if lang_norm not in DICTIONARY_LANGS:
            raise ValueError(f"Unsupported dictionary language '{lang}'. Expected one of {DICTIONARY_LANGS}.")

        pos_norm = (part_of_speech or "noun").strip().lower() or "noun"
        clean_phonetic = (phonetic or "").strip()

        with self._transaction(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO dictionary_entries(
                    word, word_lower, lang, phonetic, part_of_speech,
                    definitions_json, definitions_text, synonyms_json, antonyms_json,
                    examples_json, cross_links_json, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(word_lower, lang, part_of_speech) DO UPDATE SET
                    word = excluded.word,
                    phonetic = excluded.phonetic,
                    definitions_json = excluded.definitions_json,
                    definitions_text = excluded.definitions_text,
                    synonyms_json = excluded.synonyms_json,
                    antonyms_json = excluded.antonyms_json,
                    examples_json = excluded.examples_json,
                    cross_links_json = excluded.cross_links_json,
                    source = excluded.source
                """,
                (
                    clean_word,
                    clean_word.lower(),
                    lang_norm,
                    clean_phonetic,
                    pos_norm,
                    json.dumps(defs, ensure_ascii=False),
                    " ".join(defs),
                    json.dumps(synonyms or [], ensure_ascii=False),
                    json.dumps(antonyms or [], ensure_ascii=False),
                    json.dumps(examples or [], ensure_ascii=False),
                    json.dumps(cross_links or {}, ensure_ascii=False),
                    source,
                ),
            )
            row = conn.execute(
                "SELECT * FROM dictionary_entries WHERE word_lower = ? AND lang = ? AND part_of_speech = ?",
                (clean_word.lower(), lang_norm, pos_norm),
            ).fetchone()
        assert row is not None
        return self._row_to_dict(row)

    @staticmethod
    def _normalize_pack_record(rec: dict[str, Any], *, default_lang: str | None = None) -> tuple[Any, ...] | None:
        """Normalize CSV, standard JSONL, Wiktionary Kaikki JSONL, or WordNet JSONL into DB tuple."""
        # Detect Wiktionary Kaikki JSONL record (`senses` array)
        if "senses" in rec and isinstance(rec.get("senses"), list):
            word = str(rec.get("word") or "").strip()
            raw_lang = str(rec.get("lang_code") or rec.get("lang") or default_lang or "en").strip().lower()
            lang = _KAIKKI_LANG_MAP.get(raw_lang, "")
            if not word or lang not in DICTIONARY_LANGS:
                return None
            pos = _WN_POS_MAP.get(str(rec.get("pos") or "noun").strip().lower(), str(rec.get("pos") or "noun").strip().lower() or "noun")
            phonetic = ""
            sounds = rec.get("sounds")
            if isinstance(sounds, list):
                for s in sounds:
                    if isinstance(s, dict) and s.get("ipa"):
                        phonetic = str(s["ipa"]).strip()
                        break
            defs: list[str] = []
            syns: list[str] = []
            ants: list[str] = []
            examples: list[str] = []
            for sense in rec["senses"]:
                if not isinstance(sense, dict):
                    continue
                for g in sense.get("glosses") or sense.get("raw_glosses") or []:
                    gs = str(g).strip()
                    if gs and gs not in defs:
                        defs.append(gs)
                syns.extend(_parse_str_list(sense.get("synonyms")))
                ants.extend(_parse_str_list(sense.get("antonyms")))
                for ex in sense.get("examples") or []:
                    if isinstance(ex, dict) and ex.get("text"):
                        examples.append(str(ex["text"]).strip())
                    elif isinstance(ex, str) and ex.strip():
                        examples.append(ex.strip())
            defs = _cap_definitions(defs)
            if not defs:
                return None
            capped_examples = [e[:MAX_EXAMPLE_CHARS] for e in list(dict.fromkeys(examples))[:4]]
            return (
                word[:160],
                word[:160].lower(),
                lang,
                phonetic[:120],
                pos[:40],
                json.dumps(defs, ensure_ascii=False),
                " ".join(defs),
                json.dumps(list(dict.fromkeys(syns))[:12], ensure_ascii=False),
                json.dumps(list(dict.fromkeys(ants))[:12], ensure_ascii=False),
                json.dumps(capped_examples, ensure_ascii=False),
                "{}",
                "pack",
            )

        # Standard CSV / JSONL / WordNet JSONL record
        word = str(rec.get("word") or rec.get("lemma") or rec.get("term") or "").strip()[:160]
        raw_lang = str(rec.get("lang") or rec.get("lang_code") or rec.get("language") or default_lang or "en").strip().lower()
        lang = _KAIKKI_LANG_MAP.get(raw_lang, raw_lang)
        defs = _cap_definitions(
            _parse_definitions_list(
                rec.get("definitions") or rec.get("glosses"),
                rec.get("definition") or rec.get("gloss") or rec.get("meaning"),
            )
        )
        if not word or not defs or lang not in DICTIONARY_LANGS:
            return None
        raw_pos = str(rec.get("part_of_speech") or rec.get("pos") or "noun").strip().lower()
        pos = _WN_POS_MAP.get(raw_pos, raw_pos or "noun")[:40]
        phonetic = str(rec.get("phonetic") or rec.get("ipa") or "").strip()[:120]
        syns = _parse_str_list(rec.get("synonyms"))
        ants = _parse_str_list(rec.get("antonyms"))
        examples = [e[:MAX_EXAMPLE_CHARS] for e in _parse_str_list(rec.get("examples") or rec.get("example"))[:4]]
        cross = _parse_cross_links(rec.get("cross_links"))
        return (
            word,
            word.lower(),
            lang,
            phonetic,
            pos,
            json.dumps(defs, ensure_ascii=False),
            " ".join(defs),
            json.dumps(syns[:12], ensure_ascii=False),
            json.dumps(ants[:12], ensure_ascii=False),
            json.dumps(examples, ensure_ascii=False),
            json.dumps(cross, ensure_ascii=False),
            "pack",
        )

    def _iter_pack_stream(
        self,
        stream: TextIO,
        fmt: str,
        *,
        default_lang: str | None = None,
    ) -> Iterator[tuple[Any, ...] | None]:
        """Yield normalized 12-tuples (or `None` for skipped rows) lazily with O(1) RAM and bounded lines."""
        bounded_stream: Any = (
            stream if isinstance(stream, _BoundedLineTextStream) else _BoundedLineTextStream(stream)
        )
        if fmt == "csv":
            reader = csv.DictReader(bounded_stream)
            for raw in reader:
                if not raw:
                    continue
                rec = {(k or "").strip().lower(): v for k, v in raw.items()}
                yield self._normalize_pack_record(rec, default_lang=default_lang)
        elif fmt == "tsv":
            first_line = ""
            for ln in bounded_stream:
                s = ln.strip()
                if s and not s.startswith("#"):
                    first_line = ln
                    break
            if not first_line:
                return
            first_cols = [c.strip().lower() for c in first_line.rstrip("\r\n").split("\t")]
            has_header = any(c in ("word", "lemma", "definition", "gloss") for c in first_cols)
            if has_header:
                def _non_comment_lines() -> Iterator[str]:
                    yield first_line
                    for ln in bounded_stream:
                        s = ln.strip()
                        if s and not s.startswith("#"):
                            yield ln

                reader = csv.DictReader(_non_comment_lines(), delimiter="\t")
                for raw in reader:
                    rec = {(k or "").strip().lower(): v for k, v in raw.items()}
                    yield self._normalize_pack_record(rec, default_lang=default_lang)
            else:
                def _all_data_lines() -> Iterator[str]:
                    yield first_line
                    for ln in bounded_stream:
                        s = ln.strip()
                        if s and not s.startswith("#"):
                            yield ln

                for ln in _all_data_lines():
                    cols = ln.rstrip("\r\n").split("\t")
                    if len(cols) < 3:
                        yield None
                        continue
                    rec = {
                        "lemma": cols[0].strip(),
                        "pos": cols[1].strip(),
                        "definition": cols[2].strip(),
                        "synonyms": cols[3].strip() if len(cols) > 3 else "",
                        "examples": cols[4].strip() if len(cols) > 4 else "",
                        "lang": cols[5].strip() if len(cols) > 5 else (default_lang or "en"),
                    }
                    yield self._normalize_pack_record(rec, default_lang=default_lang)
        elif fmt == "wordnet_data":
            wn_lang = default_lang if default_lang in DICTIONARY_LANGS else "en"
            for ln in bounded_stream:
                s = ln.strip()
                if not s or not s[0].isdigit():
                    continue
                recs = _parse_wordnet_data_line(s, default_lang=wn_lang)
                if not recs:
                    yield None
                    continue
                for rec in recs:
                    yield self._normalize_pack_record(rec, default_lang=wn_lang)
        else:
            # jsonl / ndjson (standard or Wiktionary Kaikki)
            for line_no, raw_line in enumerate(bounded_stream, start=1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    obj = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on line {line_no}: {exc}") from exc
                if not isinstance(obj, dict):
                    yield None
                    continue
                rec = {str(k).strip().lower(): v for k, v in obj.items()}
                yield self._normalize_pack_record(rec, default_lang=default_lang)

    @staticmethod
    def _flush_stage_batch(conn: sqlite3.Connection, rows: list[tuple[Any, ...]]) -> tuple[int, int]:
        """Upsert one deduplicated batch via a SQLite TEMP stage table and return `(added, updated)`."""
        if not rows:
            return 0, 0
        conn.execute("DELETE FROM _dict_import_stage;")
        conn.executemany(
            """
            INSERT INTO _dict_import_stage(
                word, word_lower, lang, phonetic, part_of_speech,
                definitions_json, definitions_text, synonyms_json, antonyms_json,
                examples_json, cross_links_json, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        updated = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM _dict_import_stage s
                JOIN dictionary_entries d
                  ON d.word_lower = s.word_lower
                 AND d.lang = s.lang
                 AND d.part_of_speech = s.part_of_speech
                """
            ).fetchone()[0]
        )
        added = len(rows) - updated
        conn.execute(
            """
            INSERT INTO dictionary_entries(
                word, word_lower, lang, phonetic, part_of_speech,
                definitions_json, definitions_text, synonyms_json, antonyms_json,
                examples_json, cross_links_json, source
            )
            SELECT
                word, word_lower, lang, phonetic, part_of_speech,
                definitions_json, definitions_text, synonyms_json, antonyms_json,
                examples_json, cross_links_json, source
            FROM _dict_import_stage
            WHERE 1=1
            ON CONFLICT(word_lower, lang, part_of_speech) DO UPDATE SET
                phonetic = CASE WHEN excluded.phonetic != '' THEN excluded.phonetic ELSE dictionary_entries.phonetic END,
                definitions_json = excluded.definitions_json,
                definitions_text = excluded.definitions_text,
                synonyms_json = excluded.synonyms_json,
                antonyms_json = excluded.antonyms_json,
                examples_json = excluded.examples_json,
                cross_links_json = CASE WHEN excluded.cross_links_json != '{}' THEN excluded.cross_links_json ELSE dictionary_entries.cross_links_json END,
                source = excluded.source
            """
        )
        return added, updated

    def import_pack_stream(
        self,
        stream: TextIO,
        *,
        filename: str,
        fmt: str | None = None,
        batch_size: int = 5000,
        default_lang: str | None = None,
        rebuild_fts: bool = True,
        progress_cb: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Stream a large offline pack into `data/dictionary.db` in low-RAM batched transactions."""
        t0 = time.perf_counter()
        resolved_fmt = fmt or detect_pack_format(filename)[0]
        eff_batch = max(100, min(int(batch_size), 50000))
        norm_default_lang = (default_lang or "").strip().lower() or None
        if norm_default_lang and norm_default_lang not in DICTIONARY_LANGS:
            raise ValueError(f"Unsupported default language '{default_lang}'. Expected one of {DICTIONARY_LANGS}.")

        added = 0
        updated = 0
        skipped = 0
        processed = 0
        batches = 0

        conn = self._connect(isolation_level=None)
        triggers_dropped = False
        try:
            conn.execute(
                """
                CREATE TEMP TABLE IF NOT EXISTS _dict_import_stage (
                    word TEXT NOT NULL,
                    word_lower TEXT NOT NULL,
                    lang TEXT NOT NULL,
                    phonetic TEXT NOT NULL,
                    part_of_speech TEXT NOT NULL,
                    definitions_json TEXT NOT NULL,
                    definitions_text TEXT NOT NULL,
                    synonyms_json TEXT NOT NULL,
                    antonyms_json TEXT NOT NULL,
                    examples_json TEXT NOT NULL,
                    cross_links_json TEXT NOT NULL,
                    source TEXT NOT NULL
                );
                """
            )

            if rebuild_fts:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute("DROP TRIGGER IF EXISTS dictionary_entries_ai;")
                conn.execute("DROP TRIGGER IF EXISTS dictionary_entries_ad;")
                conn.execute("DROP TRIGGER IF EXISTS dictionary_entries_au;")
                conn.execute("COMMIT;")
                triggers_dropped = True

            batch_map: dict[tuple[str, str, str], tuple[Any, ...]] = {}

            def _commit_current_batch() -> None:
                nonlocal added, updated, batches
                if not batch_map:
                    return
                rows = list(batch_map.values())
                batch_map.clear()
                conn.execute("BEGIN IMMEDIATE;")
                try:
                    b_add, b_upd = self._flush_stage_batch(conn, rows)
                    conn.execute("COMMIT;")
                except Exception:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK;")
                    raise
                added += b_add
                updated += b_upd
                batches += 1
                if progress_cb:
                    progress_cb(
                        {
                            "processed": processed,
                            "added": added,
                            "updated": updated,
                            "skipped": skipped,
                            "batches": batches,
                            "elapsed_s": time.perf_counter() - t0,
                        }
                    )

            for tup in self._iter_pack_stream(stream, resolved_fmt, default_lang=norm_default_lang):
                processed += 1
                if tup is None:
                    skipped += 1
                    continue
                key = (str(tup[1]), str(tup[2]), str(tup[4]))
                if key in batch_map:
                    batch_map[key] = _merge_pack_tuples(batch_map[key], tup)
                    skipped += 1
                else:
                    batch_map[key] = tup
                if len(batch_map) >= eff_batch:
                    _commit_current_batch()

            _commit_current_batch()

            if triggers_dropped:
                conn.execute("BEGIN IMMEDIATE;")
                try:
                    conn.execute("INSERT INTO dictionary_fts(dictionary_fts) VALUES('rebuild');")
                    for stmt in _FTS_TRIGGERS_SQL.split("END;"):
                        s = stmt.strip()
                        if s:
                            conn.execute(s + "\nEND;")
                    conn.execute("ANALYZE;")
                    conn.execute("COMMIT;")
                    triggers_dropped = False
                except Exception:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK;")
                    raise
            elif added + updated >= 500:
                conn.execute("ANALYZE;")
        finally:
            if triggers_dropped:
                try:
                    conn.execute("BEGIN IMMEDIATE;")
                    conn.execute("INSERT INTO dictionary_fts(dictionary_fts) VALUES('rebuild');")
                    for stmt in _FTS_TRIGGERS_SQL.split("END;"):
                        s = stmt.strip()
                        if s:
                            conn.execute(s + "\nEND;")
                    conn.execute("COMMIT;")
                except Exception:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK;")
            conn.close()

        st = self.stats()
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {
            "imported": added + updated,
            "added": added,
            "updated": updated,
            "skipped": skipped,
            "total_entries": st["total_entries"],
            "by_lang": st["by_lang"],
            "elapsed_ms": elapsed_ms,
            "filename": Path(filename).name,
            "used_ai": False,
        }

    def import_pack_file(
        self,
        path: Path | str,
        *,
        original_filename: str | None = None,
        batch_size: int = 5000,
        default_lang: str | None = None,
        rebuild_fts: bool | None = None,
        max_uncompressed_bytes: int = MAX_IMPORT_UNCOMPRESSED_BYTES,
        progress_cb: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Stream an on-disk `.jsonl`, `.jsonl.gz`, `.csv`, `.csv.gz`, `.tsv`, or WordNet file into SQLite."""
        fp = Path(path)
        if not fp.is_file():
            raise ValueError(f"Dictionary pack file not found: {fp}")
        eff_name = original_filename or fp.name
        fmt, is_gz = detect_pack_format(eff_name)
        file_bytes = fp.stat().st_size
        if file_bytes == 0:
            raise ValueError("Dictionary pack file is empty.")
        do_rebuild = rebuild_fts if rebuild_fts is not None else (is_gz or file_bytes >= 256 * 1024)

        try:
            if is_gz:
                with gzip.open(fp, "rb") as gz_raw:
                    bounded_raw = _BoundedByteStream(gz_raw, max_bytes=max_uncompressed_bytes)
                    text_stream = io.TextIOWrapper(bounded_raw, encoding="utf-8-sig", newline="")
                    return self.import_pack_stream(
                        text_stream,
                        filename=eff_name,
                        fmt=fmt,
                        batch_size=batch_size,
                        default_lang=default_lang,
                        rebuild_fts=do_rebuild,
                        progress_cb=progress_cb,
                    )
            with open(fp, "rb") as raw_fh:
                bounded_raw = _BoundedByteStream(raw_fh, max_bytes=max_uncompressed_bytes)
                text_stream = io.TextIOWrapper(bounded_raw, encoding="utf-8-sig", newline="")
                return self.import_pack_stream(
                    text_stream,
                    filename=eff_name,
                    fmt=fmt,
                    batch_size=batch_size,
                    default_lang=default_lang,
                    rebuild_fts=do_rebuild,
                    progress_cb=progress_cb,
                )
        except (UnicodeDecodeError, gzip.BadGzipFile, OSError) as exc:
            raise ValueError(f"Could not read dictionary pack '{Path(eff_name).name}': {exc}") from exc

    def import_pack(
        self,
        content: bytes,
        *,
        filename: str,
        batch_size: int = 5000,
        default_lang: str | None = None,
        rebuild_fts: bool | None = None,
        max_uncompressed_bytes: int = MAX_IMPORT_UNCOMPRESSED_BYTES,
    ) -> dict[str, Any]:
        """Bulk import offline CSV, TSV (WordNet), JSONL, or `.gz` packs from raw bytes."""
        fmt, is_gz = detect_pack_format(filename)
        if not content:
            raise ValueError("Dictionary pack is empty.")
        if not is_gz and len(content) > max_uncompressed_bytes:
            raise ValueError(
                f"Dictionary pack exceeds maximum uncompressed size limit ({max(1, max_uncompressed_bytes // (1024 * 1024))} MB)."
            )
        do_rebuild = rebuild_fts if rebuild_fts is not None else (is_gz or len(content) >= 256 * 1024)
        try:
            if is_gz:
                with gzip.GzipFile(fileobj=io.BytesIO(content), mode="rb") as gz_raw:
                    bounded_raw = _BoundedByteStream(gz_raw, max_bytes=max_uncompressed_bytes)
                    text_stream = io.TextIOWrapper(bounded_raw, encoding="utf-8-sig", newline="")
                    return self.import_pack_stream(
                        text_stream,
                        filename=filename,
                        fmt=fmt,
                        batch_size=batch_size,
                        default_lang=default_lang,
                        rebuild_fts=do_rebuild,
                    )
            text = content.decode("utf-8-sig")
            return self.import_pack_stream(
                io.StringIO(text),
                filename=filename,
                fmt=fmt,
                batch_size=batch_size,
                default_lang=default_lang,
                rebuild_fts=do_rebuild,
            )
        except (UnicodeDecodeError, gzip.BadGzipFile, OSError) as exc:
            raise ValueError(f"Dictionary pack must be valid UTF-8 (or gzipped UTF-8): {exc}") from exc

    def stats(self) -> dict[str, Any]:
        """Return offline dictionary statistics grouped by language."""
        with self._read_conn() as conn:
            total = int(conn.execute("SELECT COUNT(*) FROM dictionary_entries").fetchone()[0])
            by_lang = {lang: 0 for lang in DICTIONARY_LANGS}
            for r in conn.execute("SELECT lang, COUNT(*) AS c FROM dictionary_entries GROUP BY lang").fetchall():
                by_lang[str(r["lang"])] = int(r["c"])
        return {
            "total_entries": total,
            "by_lang": by_lang,
            "db_path": str(self.db_path),
            "used_ai": False,
        }

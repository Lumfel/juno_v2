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
import io
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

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

                CREATE VIRTUAL TABLE IF NOT EXISTS dictionary_fts USING fts5(
                    word,
                    lang,
                    part_of_speech,
                    definitions_text,
                    synonyms_json,
                    examples_json,
                    cross_links_json,
                    content='dictionary_entries',
                    content_rowid='id'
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
        defs = json.loads(row["definitions_json"] or "[]")
        if not isinstance(defs, list):
            defs = [str(defs)] if defs else []
        return {
            "id": int(row["id"]),
            "word": str(row["word"]),
            "lang": str(row["lang"]),
            "phonetic": str(row["phonetic"] or ""),
            "part_of_speech": str(row["part_of_speech"] or "noun"),
            "definitions": [str(d) for d in defs if str(d).strip()],
            "synonyms": json.loads(row["synonyms_json"] or "[]"),
            "antonyms": json.loads(row["antonyms_json"] or "[]"),
            "examples": json.loads(row["examples_json"] or "[]"),
            "cross_links": json.loads(row["cross_links_json"] or "{}"),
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

        with self._transaction() as conn:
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

            # Cross-language links lookup (e.g., looking up 'tubig' finds linked 'water'/'agua')
            cross_matches: list[dict[str, Any]] = []
            match_terms = [low]
            if resolved_lemma and resolved_lemma not in match_terms:
                match_terms.append(resolved_lemma)
            for term in match_terms:
                like_pat = f'%"{term}"%'
                c_rows = conn.execute(
                    "SELECT * FROM dictionary_entries WHERE lower(cross_links_json) LIKE ? LIMIT 12",
                    (like_pat,),
                ).fetchall()
                for r in c_rows:
                    item = self._row_to_dict(r)
                    if item["id"] not in seen_ids:
                        cross_matches.append(item)
                        seen_ids.add(item["id"])

            # Related FTS5 matches (search both surface form and resolved lemma)
            related: list[dict[str, Any]] = []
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
                r_sql += "ORDER BY bm25(dictionary_fts) LIMIT 10"
                try:
                    for r in conn.execute(r_sql, r_params).fetchall():
                        item = self._row_to_dict(r)
                        if item["id"] not in seen_ids:
                            related.append(item)
                            seen_ids.add(item["id"])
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
        """Fast prefix, lemmatized, and fuzzy FTS5 search with optional language filter."""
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
        with self._transaction() as conn:
            if q:
                q_low = q.lower()
                # 1. Exact + lemmatized headword matches first
                cands = lemmatize_word(q_low, lang=lang_norm) or [q_low]
                placeholders = ",".join("?" for _ in cands)
                case_parts = " ".join(f"WHEN d.word_lower = ? THEN {i}" for i in range(len(cands)))
                where_extra = (" AND " + " AND ".join(filters)) if filters else ""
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

                # 2. FTS5 prefix & full-text search
                if len(entries) < lim:
                    fts_q = _safe_fts_query(q)
                    if fts_q:
                        sql_fts = (
                            "SELECT d.* FROM dictionary_fts f "
                            "JOIN dictionary_entries d ON d.id = f.rowid "
                            f"WHERE dictionary_fts MATCH ?{where_extra} "
                            "ORDER BY CASE WHEN d.word_lower LIKE ? THEN 0 ELSE 1 END, bm25(dictionary_fts) "
                            "LIMIT ?"
                        )
                        try:
                            for r in conn.execute(sql_fts, [fts_q, *params, f"{q_low}%", lim]).fetchall():
                                item = self._row_to_dict(r)
                                if item["id"] not in seen_ids:
                                    entries.append(item)
                                    seen_ids.add(item["id"])
                                    if len(entries) >= lim:
                                        break
                        except sqlite3.OperationalError:
                            pass

                # 3. Fuzzy edit-distance fallback on headwords if query had typos
                if not entries and len(q_low) >= 3 and " " not in q_low:
                    where_clause = ("WHERE " + " AND ".join(filters)) if filters else ""
                    pool_rows = conn.execute(
                        f"SELECT d.* FROM dictionary_entries d {where_clause} "
                        "AND length(d.word_lower) BETWEEN ? AND ?"
                        if where_clause
                        else "SELECT d.* FROM dictionary_entries d WHERE length(d.word_lower) BETWEEN ? AND ?",
                        [*params, max(2, len(q_low) - 2), len(q_low) + 2],
                    ).fetchall()
                    scored: list[tuple[int, int, dict[str, Any]]] = []
                    for r in pool_rows:
                        w = str(r["word_lower"])
                        dist = _damerau_levenshtein(q_low, w, max_dist=2)
                        if dist <= 2:
                            same_first = 0 if w[:1] == q_low[:1] else 1
                            scored.append((dist, same_first, self._row_to_dict(r)))
                    scored.sort(key=lambda t: (t[0], t[1], t[2]["word"].lower()))
                    entries = [t[2] for t in scored[:lim]]
            else:
                where_clause = ("WHERE " + " AND ".join(filters)) if filters else ""
                sql = (
                    f"SELECT d.* FROM dictionary_entries d {where_clause} "
                    "ORDER BY d.word_lower ASC, d.lang ASC LIMIT ?"
                )
                rows = conn.execute(sql, [*params, lim]).fetchall()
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
    def _normalize_pack_record(rec: dict[str, Any]) -> tuple[Any, ...] | None:
        """Normalize CSV, standard JSONL, Wiktionary Kaikki JSONL, or WordNet JSONL into DB tuple."""
        # Detect Wiktionary Kaikki JSONL record (`senses` array)
        if "senses" in rec and isinstance(rec.get("senses"), list):
            word = str(rec.get("word") or "").strip()
            raw_lang = str(rec.get("lang_code") or rec.get("lang") or "en").strip().lower()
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
            if not defs:
                return None
            return (
                word,
                word.lower(),
                lang,
                phonetic,
                pos,
                json.dumps(defs[:8], ensure_ascii=False),
                " ".join(defs[:8]),
                json.dumps(list(dict.fromkeys(syns))[:12], ensure_ascii=False),
                json.dumps(list(dict.fromkeys(ants))[:12], ensure_ascii=False),
                json.dumps(list(dict.fromkeys(examples))[:4], ensure_ascii=False),
                "{}",
                "pack",
            )

        # Standard CSV / JSONL / WordNet JSONL record
        word = str(rec.get("word") or rec.get("lemma") or rec.get("term") or "").strip()
        raw_lang = str(rec.get("lang") or rec.get("lang_code") or rec.get("language") or "en").strip().lower()
        lang = _KAIKKI_LANG_MAP.get(raw_lang, raw_lang)
        defs = _parse_definitions_list(
            rec.get("definitions") or rec.get("glosses"),
            rec.get("definition") or rec.get("gloss") or rec.get("meaning"),
        )
        if not word or not defs or lang not in DICTIONARY_LANGS:
            return None
        raw_pos = str(rec.get("part_of_speech") or rec.get("pos") or "noun").strip().lower()
        pos = _WN_POS_MAP.get(raw_pos, raw_pos or "noun")
        phonetic = str(rec.get("phonetic") or rec.get("ipa") or "").strip()
        syns = _parse_str_list(rec.get("synonyms"))
        ants = _parse_str_list(rec.get("antonyms"))
        examples = _parse_str_list(rec.get("examples") or rec.get("example"))
        cross = _parse_cross_links(rec.get("cross_links"))
        return (
            word,
            word.lower(),
            lang,
            phonetic,
            pos,
            json.dumps(defs[:8], ensure_ascii=False),
            " ".join(defs[:8]),
            json.dumps(syns[:12], ensure_ascii=False),
            json.dumps(ants[:12], ensure_ascii=False),
            json.dumps(examples[:4], ensure_ascii=False),
            json.dumps(cross, ensure_ascii=False),
            "pack",
        )

    def import_pack(self, content: bytes, *, filename: str) -> dict[str, Any]:
        """Bulk import offline CSV, JSONL, Wiktionary Kaikki JSONL, or WordNet TSV packs."""
        ext = Path(filename or "").suffix.lower()
        if ext not in (".csv", ".tsv", ".jsonl", ".ndjson"):
            raise ValueError("Offline dictionary pack must be a .csv, .tsv, or .jsonl file.")

        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Dictionary pack must be UTF-8 encoded text.") from exc

        batch: list[tuple[Any, ...]] = []
        imported = 0
        skipped = 0

        if ext == ".csv":
            reader = csv.DictReader(io.StringIO(text))
            for raw in reader:
                if not raw:
                    continue
                rec = {(k or "").strip().lower(): v for k, v in raw.items()}
                tup = self._normalize_pack_record(rec)
                if tup is None:
                    skipped += 1
                else:
                    batch.append(tup)
                    imported += 1
        elif ext == ".tsv":
            # Support both headered TSV and headerless WordNet TSV (`lemma\tpos\tdefinition[\tsynonyms[\texample]]`)
            lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
            if lines:
                first_cols = [c.strip().lower() for c in lines[0].split("\t")]
                has_header = any(c in ("word", "lemma", "definition", "gloss") for c in first_cols)
                if has_header:
                    reader = csv.DictReader(io.StringIO("\n".join(lines)), delimiter="\t")
                    for raw in reader:
                        rec = {(k or "").strip().lower(): v for k, v in raw.items()}
                        tup = self._normalize_pack_record(rec)
                        if tup is None:
                            skipped += 1
                        else:
                            batch.append(tup)
                            imported += 1
                else:
                    for ln in lines:
                        cols = ln.split("\t")
                        if len(cols) < 3:
                            skipped += 1
                            continue
                        rec = {
                            "lemma": cols[0].strip(),
                            "pos": cols[1].strip(),
                            "definition": cols[2].strip(),
                            "synonyms": cols[3].strip() if len(cols) > 3 else "",
                            "examples": cols[4].strip() if len(cols) > 4 else "",
                            "lang": cols[5].strip() if len(cols) > 5 else "en",
                        }
                        tup = self._normalize_pack_record(rec)
                        if tup is None:
                            skipped += 1
                        else:
                            batch.append(tup)
                            imported += 1
        else:
            for line_no, raw_line in enumerate(text.splitlines(), start=1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    obj = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on line {line_no}: {exc}") from exc
                if not isinstance(obj, dict):
                    skipped += 1
                    continue
                rec = {str(k).strip().lower(): v for k, v in obj.items()}
                tup = self._normalize_pack_record(rec)
                if tup is None:
                    skipped += 1
                else:
                    batch.append(tup)
                    imported += 1

        if batch:
            with self._transaction(immediate=True) as conn:
                conn.executemany(
                    """
                    INSERT INTO dictionary_entries(
                        word, word_lower, lang, phonetic, part_of_speech,
                        definitions_json, definitions_text, synonyms_json, antonyms_json,
                        examples_json, cross_links_json, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(word_lower, lang, part_of_speech) DO UPDATE SET
                        phonetic = CASE WHEN excluded.phonetic != '' THEN excluded.phonetic ELSE dictionary_entries.phonetic END,
                        definitions_json = excluded.definitions_json,
                        definitions_text = excluded.definitions_text,
                        synonyms_json = excluded.synonyms_json,
                        antonyms_json = excluded.antonyms_json,
                        examples_json = excluded.examples_json,
                        cross_links_json = excluded.cross_links_json,
                        source = excluded.source
                    """,
                    batch,
                )

        st = self.stats()
        return {
            "imported": imported,
            "skipped": skipped,
            "total_entries": st["total_entries"],
            "filename": Path(filename).name,
            "used_ai": False,
        }

    def stats(self) -> dict[str, Any]:
        """Return offline dictionary statistics grouped by language."""
        with self._transaction() as conn:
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

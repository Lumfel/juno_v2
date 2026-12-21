"""Versh-Style Songwriting Notebook (`songs`, `song_memos`) — 100% Offline SQLite & Pure-Algorithm Word Help.

Strictly enforces rules.md:
- 100% offline, zero AI calls.
- Persists structured songs (collapsible color-coded sections, inline [Chord] lyrics, alternate line takes)
  in `G:\\june\\juno_v2\\data\\juno.db`.
- Persists per-section voice memos as files under `G:\\june\\juno_v2\\media\\song_memos\\` (never SQLite blobs).
- Pure-algorithm English syllable counting, phonetic suffix/vowel-coda rhyme matching against Juno's offline
  4-language Dictionary & Slang database, and `.md` / `.json` export.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from .db import JunoDatabase, _exec_sql_statements, utc_now_iso
from .dictionary import OfflineDictionary
from .documents import DEFAULT_MEDIA_DIR

SONGS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS songs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT 'Untitled Song',
    artist TEXT NOT NULL DEFAULT '',
    key_sig TEXT NOT NULL DEFAULT 'C',
    bpm INTEGER NOT NULL DEFAULT 92,
    capo INTEGER NOT NULL DEFAULT 0,
    sections_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS song_memos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    song_id INTEGER NOT NULL REFERENCES songs(id) ON DELETE CASCADE,
    section_id TEXT NOT NULL DEFAULT '',
    label TEXT NOT NULL DEFAULT 'Voice Memo',
    filename TEXT NOT NULL,
    duration_s REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_songs_updated ON songs(updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_song_memos_song ON song_memos(song_id, section_id);
"""

ALLOWED_MEMO_EXTS = {".wav", ".webm", ".ogg", ".mp3", ".m4a"}
MAX_MEMO_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_LINE_CHARS = 500
MAX_SONG_CHARS = 32_000


def _has_valid_audio_magic(raw: bytes) -> bool:
    """Verify basic audio container magic bytes (WAV/WebM/Ogg/MP3/M4A) to reject disguised uploads (V2-M-03)."""
    if len(raw) < 4:
        return False
    if raw.startswith(b"RIFF") and len(raw) >= 12 and raw[8:12] == b"WAVE":
        return True
    if raw.startswith(b"OggS") or raw.startswith(b"ID3") or raw.startswith(b"\x1a\x45\xdf\xa3"):
        return True
    if raw[0] == 0xFF and (raw[1] & 0xE0) == 0xE0:  # MP3 frame sync
        return True
    if len(raw) >= 12 and raw[4:8] == b"ftyp":  # M4A / MP4 audio
        return True
    return False

_CHORD_TAG_RE = re.compile(r"\[[^\]]+\]")
_WORD_ALPHA_RE = re.compile(r"[A-Za-z']+")
_VOWEL_GROUP_RE = re.compile(r"[aeiouy]+", re.IGNORECASE)
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")

# Built-in offline songwriting rhyme vocabulary supplement (augments OfflineDictionary)
_EXTRA_SONG_WORDS: tuple[str, ...] = (
    "night", "light", "bright", "flight", "sight", "tight", "white", "write", "midnight", "starlight",
    "day", "way", "stay", "play", "gray", "grey", "sway", "away", "today", "say",
    "rain", "pain", "train", "windowpane", "lane", "again", "remain", "chain", "vain",
    "heart", "start", "part", "apart", "dark", "spark", "mark", "park",
    "dream", "stream", "beam", "gleam", "seem", "theme", "team",
    "sky", "high", "fly", "by", "cry", "try", "why", "goodbye", "lullaby",
    "time", "rhyme", "chime", "climb", "prime", "line", "shine", "mine", "fine", "pine", "divine",
    "fire", "wire", "higher", "desire", "choir", "quiet",
    "sea", "free", "me", "be", "tree", "key", "breeze", "trees", "please", "ease",
    "blue", "true", "you", "through", "new", "view", "knew", "dew",
    "gold", "hold", "cold", "old", "told", "fold", "bold", "soul", "whole", "glow", "slow", "snow", "know", "flow", "go",
    "hand", "sand", "land", "stand", "band", "grand", "plan",
    "moon", "soon", "tune", "june", "noon", "bloom", "room",
    "home", "alone", "stone", "tone", "bone", "roam", "foam",
    "fade", "shade", "made", "blade", "glade", "wait", "late", "fate", "gate",
    "fall", "call", "wall", "all", "small", "tall", "hall",
    "wind", "find", "mind", "kind", "blind", "behind", "rewind",
    "song", "long", "strong", "belong", "along", "dawn", "gone", "drawn",
    "still", "hill", "fill", "will", "chill", "thrill", "window", "shadow", "meadow",
    "grace", "place", "space", "trace", "face", "chase", "embrace",
    "sound", "ground", "found", "round", "bound", "around", "cloud", "loud",
    "glass", "pass", "grass", "fast", "last", "past", "cast",
)


def default_starter_sections() -> list[dict[str, Any]]:
    return [
        {
            "id": "sec_v1",
            "label": "Verse 1",
            "color": "#38bdf8",
            "collapsed": False,
            "lines": [
                {
                    "id": "ln_1",
                    "text": "[C]Soft blue harbor in the [G]midnight rain",
                    "alternates": ["[C]Quiet lantern by the [G]windowpane"],
                    "active_alt": -1,
                },
                {
                    "id": "ln_2",
                    "text": "[Am]Every melody [F]calls your name again",
                    "alternates": [],
                    "active_alt": -1,
                },
            ],
        },
        {
            "id": "sec_ch1",
            "label": "Chorus",
            "color": "#f59e0b",
            "collapsed": False,
            "lines": [
                {
                    "id": "ln_3",
                    "text": "[F]Hold the starlight [G]while the night stays [C]clear",
                    "alternates": [],
                    "active_alt": -1,
                },
                {
                    "id": "ln_4",
                    "text": "[Am]Every quiet chord [G]brings the morning [C]near",
                    "alternates": [],
                    "active_alt": -1,
                },
            ],
        },
        {
            "id": "sec_br1",
            "label": "Bridge",
            "color": "#a78bfa",
            "collapsed": False,
            "lines": [
                {
                    "id": "ln_5",
                    "text": "[Dm]Paper notes and [Am]silver strings [G]align",
                    "alternates": [],
                    "active_alt": -1,
                }
            ],
        },
    ]


def count_word_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", (word or "").lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = _VOWEL_GROUP_RE.findall(w)
    return max(1, len(groups))


def count_line_syllables(line_text: str) -> int:
    lyrics_only = _CHORD_TAG_RE.sub("", line_text or "")
    words = _WORD_ALPHA_RE.findall(lyrics_only)
    return sum(count_word_syllables(w) for w in words)


def _rhyme_tail(word: str) -> tuple[str, str]:
    """Return `(perfect_tail, vowel_nucleus)` for pure-algorithm offline rhyme matching."""
    w = re.sub(r"[^a-z]", "", (word or "").lower())
    if not w:
        return "", ""
    # Strip trailing silent 'e' when preceded by consonant for phonetic comparison
    stem = w[:-1] if len(w) > 3 and w.endswith("e") and w[-2] not in "aeiouy" else w
    matches = list(_VOWEL_GROUP_RE.finditer(stem))
    if not matches:
        return stem[-2:], stem[-1:]
    last_v = matches[-1]
    return stem[last_v.start() :], last_v.group(0)


def find_offline_rhymes(word: str, dictionary: OfflineDictionary | None = None, *, limit: int = 24) -> dict[str, Any]:
    """Pure-algorithm offline perfect & slant rhyme finder using OfflineDictionary + song lexicon."""
    clean = re.sub(r"[^A-Za-z']", "", (word or "").strip()).lower()
    if not clean:
        return {"word": "", "syllables": 0, "perfect": [], "slant": [], "used_ai": False}

    target_tail, target_vowel = _rhyme_tail(clean)
    candidates: set[str] = set(_EXTRA_SONG_WORDS)

    if dictionary is not None:
        try:
            # Query dictionary for words ending in the last 2-3 chars or sharing vowel tail
            suffix = clean[-3:] if len(clean) >= 3 else clean[-2:]
            with dictionary._transaction() as conn:
                rows = conn.execute(
                    """
                    SELECT DISTINCT lower(word) AS w
                    FROM dict_entries
                    WHERE lang = 'en'
                      AND (lower(word) LIKE ? OR lower(word) LIKE ?)
                      AND word NOT LIKE '% %'
                    LIMIT 250
                    """,
                    (f"%{suffix}", f"%{target_tail[-2:]}" if len(target_tail) >= 2 else f"%{target_tail}"),
                ).fetchall()
                for r in rows:
                    w = str(r["w"] or "").strip()
                    if w.isalpha() and len(w) >= 2:
                        candidates.add(w)
        except Exception:
            pass

    perfect: list[str] = []
    slant: list[str] = []
    for cand in sorted(candidates):
        if cand == clean:
            continue
        c_tail, c_vowel = _rhyme_tail(cand)
        if not c_tail:
            continue
        if c_tail == target_tail or (len(target_tail) >= 3 and c_tail.endswith(target_tail[-3:])):
            perfect.append(cand)
        elif c_vowel == target_vowel and (c_tail[-1:] == target_tail[-1:] or len(c_tail) <= 2):
            slant.append(cand)

    return {
        "word": clean,
        "syllables": count_word_syllables(clean),
        "perfect": perfect[:limit],
        "slant": slant[:limit],
        "used_ai": False,
    }


def normalize_song_sections(raw: Any, *, strict: bool = False) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return default_starter_sections()
    sections: list[dict[str, Any]] = []
    total_chars = 0
    for s_idx, sec in enumerate(raw[:64]):
        if not isinstance(sec, dict):
            continue
        sec_id = str(sec.get("id") or f"sec_{s_idx + 1}").strip() or f"sec_{s_idx + 1}"
        label = str(sec.get("label") or f"Section {s_idx + 1}").strip()[:60] or f"Section {s_idx + 1}"
        color = str(sec.get("color") or "#38bdf8").strip()
        if not re.match(r"^#[0-9A-Fa-f]{6}$", color):
            color = "#38bdf8"
        collapsed = bool(sec.get("collapsed", False))
        lines_in = sec.get("lines", [])
        lines: list[dict[str, Any]] = []
        if isinstance(lines_in, list):
            for l_idx, ln in enumerate(lines_in[:160]):
                if isinstance(ln, str):
                    if strict and len(ln) > MAX_LINE_CHARS:
                        raise ValueError(f"Lyric line exceeds maximum length ({MAX_LINE_CHARS} chars).")
                    txt = ln[:MAX_LINE_CHARS]
                    total_chars += len(txt)
                    if strict and total_chars > MAX_SONG_CHARS:
                        raise ValueError(f"Song exceeds maximum total length ({MAX_SONG_CHARS} chars).")
                    lines.append({"id": f"{sec_id}_ln_{l_idx + 1}", "text": txt, "alternates": [], "active_alt": -1})
                elif isinstance(ln, dict):
                    raw_txt = str(ln.get("text") or "")
                    if strict and len(raw_txt) > MAX_LINE_CHARS:
                        raise ValueError(f"Lyric line exceeds maximum length ({MAX_LINE_CHARS} chars).")
                    txt = raw_txt[:MAX_LINE_CHARS]
                    total_chars += len(txt)
                    alts_raw = ln.get("alternates", [])
                    alts: list[str] = []
                    if isinstance(alts_raw, list):
                        for a in alts_raw[:6]:
                            a_str = str(a)
                            if strict and len(a_str) > MAX_LINE_CHARS:
                                raise ValueError(f"Alternate lyric line exceeds maximum length ({MAX_LINE_CHARS} chars).")
                            a_cut = a_str[:MAX_LINE_CHARS]
                            total_chars += len(a_cut)
                            alts.append(a_cut)
                    if strict and total_chars > MAX_SONG_CHARS:
                        raise ValueError(f"Song exceeds maximum total length ({MAX_SONG_CHARS} chars).")
                    active_alt = int(ln.get("active_alt", -1))
                    if active_alt < -1 or active_alt >= len(alts):
                        active_alt = -1
                    lines.append(
                        {
                            "id": str(ln.get("id") or f"{sec_id}_ln_{l_idx + 1}"),
                            "text": txt,
                            "alternates": alts,
                            "active_alt": active_alt,
                        }
                    )
        sections.append(
            {
                "id": sec_id,
                "label": label,
                "color": color,
                "collapsed": collapsed,
                "lines": lines,
            }
        )
    return sections


def _active_line_text(ln: dict[str, Any]) -> str:
    alt_i = int(ln.get("active_alt", -1))
    alts = ln.get("alternates") or []
    if 0 <= alt_i < len(alts):
        return str(alts[alt_i])
    return str(ln.get("text") or "")


def export_song_markdown(song: dict[str, Any]) -> str:
    lines: list[str] = [f"# {song.get('title') or 'Untitled Song'}"]
    meta_parts: list[str] = []
    if song.get("artist"):
        meta_parts.append(f"Artist: {song['artist']}")
    meta_parts.append(f"Key: {song.get('key_sig', 'C')}")
    meta_parts.append(f"Tempo: {song.get('bpm', 92)} BPM")
    if int(song.get("capo") or 0) > 0:
        meta_parts.append(f"Capo: Fret {song['capo']}")
    lines.append(" · ".join(meta_parts))
    lines.append("")
    for sec in song.get("sections", []):
        lines.append(f"## [{sec.get('label', 'Section')}]")
        for ln in sec.get("lines", []):
            txt = _active_line_text(ln)
            syl = count_line_syllables(txt)
            lines.append(f"{txt}  <!-- {syl} syl -->")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def safe_song_filename(title: str, ext: str) -> str:
    base = _SAFE_FILENAME_RE.sub("", (title or "Untitled Song").strip()).strip(" .")
    if not base:
        base = "Untitled Song"
    return f"{base[:72]}.{ext}"


class SongsService:
    """SQLite-backed Versh-style songwriting notebook + per-section voice memos on disk."""

    def __init__(
        self,
        db: JunoDatabase,
        *,
        dictionary: OfflineDictionary | None = None,
        media_dir: str | Path = DEFAULT_MEDIA_DIR,
    ) -> None:
        self.db = db
        self.dictionary = dictionary
        self.memos_dir = Path(media_dir) / "song_memos"
        self.memos_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with self.db.transaction(immediate=True) as conn:
            _exec_sql_statements(conn, SONGS_SCHEMA_SQL)

    def _hydrate_song(self, conn: Any, row: Any) -> dict[str, Any]:
        d = dict(row)
        try:
            raw_sec = json.loads(d.pop("sections_json", "[]"))
        except Exception:
            raw_sec = []
        d["sections"] = normalize_song_sections(raw_sec)
        memo_rows = conn.execute(
            "SELECT * FROM song_memos WHERE song_id = ? ORDER BY created_at DESC, id DESC",
            (int(d["id"]),),
        ).fetchall()
        d["memos"] = [
            {
                **dict(m),
                "url": f"/media/song_memos/{m['filename']}",
            }
            for m in memo_rows
        ]
        return d

    def list_songs(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT * FROM songs ORDER BY updated_at DESC, id DESC").fetchall()
            return [self._hydrate_song(conn, r) for r in rows]

    def get_song(self, song_id: int) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (song_id,)).fetchone()
            return self._hydrate_song(conn, row) if row is not None else None

    def create_song(
        self,
        *,
        title: str = "Untitled Song",
        artist: str = "",
        key_sig: str = "C",
        bpm: int = 92,
        capo: int = 0,
        sections: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        clean_title = (title or "Untitled Song").strip()[:160] or "Untitled Song"
        norm_sec = normalize_song_sections(sections, strict=True) if sections is not None else default_starter_sections()
        now = utc_now_iso()
        with self.db.transaction(immediate=True) as conn:
            cur = conn.execute(
                """
                INSERT INTO songs (title, artist, key_sig, bpm, capo, sections_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_title,
                    (artist or "").strip()[:120],
                    (key_sig or "C").strip()[:12] or "C",
                    max(30, min(260, int(bpm or 92))),
                    max(0, min(12, int(capo or 0))),
                    json.dumps(norm_sec, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._hydrate_song(conn, row)

    def update_song(
        self,
        song_id: int,
        *,
        title: str | None = None,
        artist: str | None = None,
        key_sig: str | None = None,
        bpm: int | None = None,
        capo: int | None = None,
        sections: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        current = self.get_song(song_id)
        if current is None:
            return None
        next_title = ((title or "").strip()[:160] or "Untitled Song") if title is not None else current["title"]
        next_artist = (artist or "").strip()[:120] if artist is not None else current["artist"]
        next_key = ((key_sig or "").strip()[:12] or "C") if key_sig is not None else current["key_sig"]
        next_bpm = max(30, min(260, int(bpm))) if bpm is not None else int(current["bpm"])
        next_capo = max(0, min(12, int(capo))) if capo is not None else int(current["capo"])
        next_sec = normalize_song_sections(sections, strict=True) if sections is not None else current["sections"]
        now = utc_now_iso()
        with self.db.transaction(immediate=True) as conn:
            conn.execute(
                """
                UPDATE songs
                SET title = ?, artist = ?, key_sig = ?, bpm = ?, capo = ?, sections_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    next_title,
                    next_artist,
                    next_key,
                    next_bpm,
                    next_capo,
                    json.dumps(next_sec, ensure_ascii=False),
                    now,
                    song_id,
                ),
            )
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (song_id,)).fetchone()
            return self._hydrate_song(conn, row)

    def delete_song(self, song_id: int) -> bool:
        with self.db.transaction(immediate=True) as conn:
            memos = conn.execute("SELECT filename FROM song_memos WHERE song_id = ?", (song_id,)).fetchall()
            cur = conn.execute("DELETE FROM songs WHERE id = ?", (song_id,))
            deleted = cur.rowcount > 0
        if deleted:
            for m in memos:
                fp = (self.memos_dir / str(m["filename"])).resolve()
                if self.memos_dir.resolve() in fp.parents and fp.is_file():
                    try:
                        fp.unlink()
                    except OSError:
                        pass
        return deleted

    def save_memo(
        self,
        song_id: int,
        *,
        section_id: str,
        raw_bytes: bytes,
        filename: str = "memo.wav",
        label: str = "Voice Memo",
        duration_s: float = 0.0,
    ) -> dict[str, Any]:
        if self.get_song(song_id) is None:
            raise LookupError(f"Song #{song_id} not found.")
        if not raw_bytes:
            raise ValueError("Uploaded voice memo is empty.")
        if len(raw_bytes) > MAX_MEMO_BYTES:
            raise ValueError("Voice memo exceeds 20 MB limit.")
        if not _has_valid_audio_magic(raw_bytes):
            raise ValueError("Uploaded voice memo must be a valid WAV, WebM, Ogg, MP3, or M4A audio file.")
        ext = Path(filename or "memo.wav").suffix.lower()
        if ext not in ALLOWED_MEMO_EXTS:
            ext = ".wav"
        stored_name = f"song_{song_id}_{uuid.uuid4().hex[:12]}{ext}"
        dest = (self.memos_dir / stored_name).resolve()
        if self.memos_dir.resolve() not in dest.parents:
            raise ValueError("Invalid memo path.")
        dest.write_bytes(raw_bytes)
        now = utc_now_iso()
        try:
            with self.db.transaction(immediate=True) as conn:
                cur = conn.execute(
                    """
                    INSERT INTO song_memos (song_id, section_id, label, filename, duration_s, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        song_id,
                        (section_id or "").strip()[:64],
                        (label or "Voice Memo").strip()[:80] or "Voice Memo",
                        stored_name,
                        max(0.0, float(duration_s or 0.0)),
                        now,
                    ),
                )
                row = conn.execute("SELECT * FROM song_memos WHERE id = ?", (cur.lastrowid,)).fetchone()
                return {**dict(row), "url": f"/media/song_memos/{stored_name}"}
        except Exception:
            try:
                if dest.is_file():
                    dest.unlink()
            except OSError:
                pass
            raise

    def delete_memo(self, song_id: int, memo_id: int) -> bool:
        with self.db.transaction(immediate=True) as conn:
            row = conn.execute(
                "SELECT filename FROM song_memos WHERE id = ? AND song_id = ?",
                (memo_id, song_id),
            ).fetchone()
            if row is None:
                return False
            fname = str(row["filename"])
            conn.execute("DELETE FROM song_memos WHERE id = ? AND song_id = ?", (memo_id, song_id))
        fp = (self.memos_dir / fname).resolve()
        if self.memos_dir.resolve() in fp.parents and fp.is_file():
            try:
                fp.unlink()
            except OSError:
                pass
        return True

    def find_rhymes(self, word: str) -> dict[str, Any]:
        return find_offline_rhymes(word, self.dictionary)

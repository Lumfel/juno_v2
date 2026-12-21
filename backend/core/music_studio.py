"""Juno Piano & Pocket Orchestra (`music_studio`) — Sheet Parser, SQLite Store & Offline `.wav` Renderer.

Strictly enforces rules.md & phase.md (Phase 9):
- 100% offline, pure-Python stdlib (`math`, `struct`, `wave`, `sqlite3`) — zero AI, zero cloud APIs.
- Parses easy code-style Juno Sheet Notation:
  - `tempo <bpm>`, `time 4/4` (`3/4`, `6/8`)
  - `group Strings { violin, cello }` for shared sheets + solo tracks (`piano:`, `flute:`, `drums:`, ...)
  - Beat-count timings (`C4` = 1 beat, `C4:2`, `C4:4`, `C4:0.5`, `C4:0.25`, `C4:1.5`, `:w/:h/:q/:e/:s`)
  - Chords (`[C4 E4 G4]:2`), sustain holds (`~`), rests (`-`), triplets (`tri(...)`), bars (`|`),
    `repeat N { ... }`, `@bar N` (`@bar 3`, `@bar 3.5`), dynamics (`@soft`, `@loud`, `@pp`, `@mp`, `@mf`, `@ff`).
- Persists compositions & mixer settings in `G:\\june\\juno_v2\\data\\juno.db`.
- Renders offline stereo 16-bit PCM `.wav` audio for all 8 orchestra instruments and supports
  1-click saving directly into `G:\\june\\juno_v2\\music\\`.
"""

from __future__ import annotations

import io
import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from .db import ROOT_DIR, JunoDatabase, _exec_sql_statements, utc_now_iso

DEFAULT_MUSIC_EXPORT_DIR = ROOT_DIR / "music"

MAX_SHEET_CHARS = 65_536
MAX_EXPANDED_CHARS = 120_000
MAX_TOTAL_EXPANDED_CHARS = 240_000
MAX_TRACKS = 32
MAX_GROUPS = 32
MAX_REPEAT_DEPTH = 4
MAX_REPEAT_PASSES = 64
MAX_EVENTS = 8_000
MAX_BAR = 512.0
MAX_TOTAL_BEATS = 2_048.0
MAX_SYNTH_OPS = 40_000_000
MAX_XML_PARTS = 32
MAX_XML_MEASURES = 256
MAX_XML_PART_MEASURES = 4_096
MAX_XML_BYTES = 4 * 1024 * 1024  # 4 MB hard XML output ceiling
MAX_GRID_BARS = 64

ALLOWED_MUSESCORE_EXECUTABLES = frozenset(
    {"musescore4.exe", "musescore3.exe", "mscore.exe", "mscore4.exe"}
)
_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_CELL_DIRECTIVE_RE = re.compile(
    r"(?:^|\s)(?:tempo|time|group|@bar\S*|[A-Za-z_][A-Za-z0-9_-]*\s*:)",
    re.IGNORECASE,
)


def _xml_text(raw: Any) -> str:
    """Strip XML 1.0 illegal control characters before XML-escaping (V2-M-02)."""
    cleaned = _XML_CTRL_RE.sub("", str(raw or ""))
    return xml_escape(cleaned)


def _sanitize_bar_cell(raw: Any) -> str:
    """Collapse newlines and strip injected Juno sheet directives inside a single bar cell (V2-M-02)."""
    collapsed = re.sub(r"[\r\n\t\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+", " ", str(raw or "")).strip()
    if not collapsed:
        return ""
    cleaned_tokens: list[str] = []
    for tok in collapsed.split():
        low = tok.lower()
        if low in ("tempo", "time", "group") or low.startswith("@bar") or tok.endswith(":"):
            continue
        cleaned_tokens.append(tok)
    return " ".join(cleaned_tokens)[:240]


def validate_musescore_exe_path(raw_path: Any) -> str:
    """Strictly validate an optional local MuseScore executable path (V2-C-01 / V2-H-05).

    Empty string clears the setting. Any non-empty path must be an absolute path to an existing,
    non-symlink regular `.exe` file whose basename matches the MuseScore executable allowlist.
    """
    text = str(raw_path or "").strip()
    if not text:
        return ""
    if any(ch in text for ch in ("\x00", "\r", "\n")):
        raise ValueError("Invalid control character in MuseScore executable path.")
    p = Path(text)
    if not p.is_absolute():
        raise ValueError("MuseScore path must be an absolute path to a local MuseScore executable.")
    if p.is_symlink():
        raise ValueError("Symlinks are not permitted for MuseScore executable path.")
    if not p.exists() or not p.is_file():
        raise ValueError("Configured MuseScore executable does not exist or is not a regular file.")
    # Also reject symlinked parent/resolved target mismatch on basename
    resolved = p.resolve(strict=True)
    if p.name.lower() not in ALLOWED_MUSESCORE_EXECUTABLES or resolved.name.lower() not in ALLOWED_MUSESCORE_EXECUTABLES:
        allowed_list = ", ".join(sorted(ALLOWED_MUSESCORE_EXECUTABLES))
        raise ValueError(
            f"Executable '{p.name}' is not allowed. Must be one of: {allowed_list}."
        )
    if resolved.suffix.lower() != ".exe":
        raise ValueError("MuseScore path must point to a .exe executable.")
    return str(resolved)

INSTRUMENTS = (
    "piano",
    "violin",
    "viola",
    "cello",
    "flute",
    "clarinet",
    "trumpet",
    "drums",
)

ORCHESTRA_SECTIONS: list[dict[str, Any]] = [
    {"id": "keys", "label": "Keys", "color": "#38bdf8", "symbol": "brace", "order": 0},
    {"id": "strings", "label": "Strings", "color": "#f59e0b", "symbol": "bracket", "order": 1},
    {"id": "woodwinds", "label": "Woodwinds", "color": "#34d399", "symbol": "bracket", "order": 2},
    {"id": "brass", "label": "Brass", "color": "#fb7185", "symbol": "bracket", "order": 3},
    {"id": "percussion", "label": "Percussion", "color": "#a78bfa", "symbol": "bracket", "order": 4},
]

VALID_SECTIONS = tuple(s["id"] for s in ORCHESTRA_SECTIONS)

INSTRUMENT_META: dict[str, dict[str, Any]] = {
    "piano": {"label": "Piano", "abbr": "Pno.", "section": "keys", "clef": ("G", 2), "midi_program": 1},
    "violin": {"label": "Violin", "abbr": "Vln.", "section": "strings", "clef": ("G", 2), "midi_program": 41},
    "viola": {"label": "Viola", "abbr": "Vla.", "section": "strings", "clef": ("C", 3), "midi_program": 42},
    "cello": {"label": "Cello", "abbr": "Vc.", "section": "strings", "clef": ("F", 4), "midi_program": 43},
    "flute": {"label": "Flute", "abbr": "Fl.", "section": "woodwinds", "clef": ("G", 2), "midi_program": 74},
    "clarinet": {"label": "Clarinet", "abbr": "Cl.", "section": "woodwinds", "clef": ("G", 2), "midi_program": 72},
    "trumpet": {"label": "Trumpet", "abbr": "Tpt.", "section": "brass", "clef": ("G", 2), "midi_program": 57},
    "drums": {"label": "Drums / Timpani", "abbr": "Perc.", "section": "percussion", "clef": ("percussion", 2), "midi_program": 48},
}

INSTRUMENT_ALIASES: dict[str, str] = {
    "piano": "piano",
    "keys": "piano",
    "violin": "violin",
    "viola": "viola",
    "cello": "cello",
    "flute": "flute",
    "clarinet": "clarinet",
    "trumpet": "trumpet",
    "brass": "trumpet",
    "drums": "drums",
    "drum": "drums",
    "percussion": "drums",
    "timpani": "drums",
}

DURATION_ALIASES: dict[str, float] = {
    "w": 4.0,
    "h.": 3.0,
    "h": 2.0,
    "q.": 1.5,
    "q": 1.0,
    "e.": 0.75,
    "e": 0.5,
    "s": 0.25,
}

DYNAMICS_MAP: dict[str, float] = {
    "pp": 0.30,
    "soft": 0.48,
    "p": 0.48,
    "mp": 0.64,
    "mf": 0.78,
    "f": 0.90,
    "loud": 0.96,
    "ff": 1.0,
}

_NOTE_SEMITONES: dict[str, int] = {
    "C": 0,
    "D": 2,
    "E": 4,
    "F": 5,
    "G": 7,
    "A": 9,
    "B": 11,
}

_DRUM_TOKENS: dict[str, int] = {
    "kick": 36,
    "bd": 36,
    "snare": 38,
    "sd": 38,
    "hihat": 42,
    "hat": 42,
    "hh": 42,
    "timpani": 45,
    "tom": 45,
    "crash": 49,
}

_NOTE_RE = re.compile(r"^([A-Ga-g])([#b]?)(-?\d)$")
_SAFE_WAV_RE = re.compile(r"[^A-Za-z0-9._ -]+")

PIANO_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS piano_compositions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT 'Untitled Piece',
    sheet_code TEXT NOT NULL DEFAULT '',
    bpm INTEGER NOT NULL DEFAULT 96,
    time_sig TEXT NOT NULL DEFAULT '4/4',
    mixer_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_piano_updated ON piano_compositions(updated_at DESC, id DESC);
"""

STARTER_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "starlight_nocturne",
        "title": "Nocturne in Starlight",
        "bpm": 88,
        "time_sig": "4/4",
        "description": "Gentle piano arpeggios joined by Strings & Flute at bar 3.",
        "sheet_code": """# Nocturne in Starlight — Juno Pocket Orchestra
tempo 88
time 4/4

group Strings { violin, cello }

piano:
  @soft
  repeat 2 {
    C4:0.5 G4:0.5 E5:0.5 G4:0.5 C5:0.5 G4:0.5 E5:0.5 G4:0.5 |
    A3:0.5 E4:0.5 C5:0.5 E4:0.5 A4:0.5 E4:0.5 C5:0.5 E4:0.5 |
    F3:0.5 C4:0.5 A4:0.5 C4:0.5 F4:0.5 C4:0.5 A4:0.5 C4:0.5 |
    G3:0.5 D4:0.5 B4:0.5 D4:0.5 G4:1 B4:1 |
  }

Strings:
  @bar 3
  @mf
  E4:2 ~ G4:1 E4:1 | C4:2 ~ A3:2 |
  F4:2 A4:1 G4:1 | G4:4 |

flute:
  @bar 5
  @soft
  G5:1.5 E5:0.5 C5:2 | A4:1 C5:1 E5:2 |
  tri(F5 G5 A5):1.5 G5:0.5 E5:2 | D5:3 - |
""",
    },
    {
        "id": "pocket_quartet",
        "title": "Pocket String Quartet",
        "bpm": 104,
        "time_sig": "4/4",
        "description": "Violin, Viola, and Cello weaving harmonic counterpoint with Clarinet.",
        "sheet_code": """# Pocket String Quartet
tempo 104
time 4/4

violin:
  @mf
  repeat 2 {
    G4:1 B4:1 D5:1.5 C5:0.5 | B4:1 A4:1 G4:2 |
    E4:1 G4:1 C5:1 B4:1 | A4:2 D5:2 |
  }

viola:
  @soft
  repeat 2 {
    D4:2 G4:2 | D4:2 B3:2 |
    C4:2 E4:2 | D4:2 F#4:2 |
  }

cello:
  @mf
  repeat 2 {
    G2:2 ~ B2:2 | G2:2 ~ G2:2 |
    C3:2 ~ C3:2 | D3:2 ~ D2:2 |
  }

clarinet:
  @bar 3
  @soft
  E5:1 D5:1 C5:1 B4:1 | A4:2 D5:2 |
""",
    },
    {
        "id": "coffee_waltz",
        "title": "Morning Coffee Waltz (3/4)",
        "bpm": 112,
        "time_sig": "3/4",
        "description": "Warm 3/4 waltz with Piano chords, Flute lead, and gentle Timpani.",
        "sheet_code": """# Morning Coffee Waltz (3/4 Time)
tempo 112
time 3/4

piano:
  @mf
  repeat 2 {
    C3:1 [E4 G4]:1 [E4 G4]:1 | A2:1 [C4 E4]:1 [C4 E4]:1 |
    F2:1 [A3 C4]:1 [A3 C4]:1 | G2:1 [B3 D4]:1 [B3 D4]:1 |
  }

flute:
  @bar 2
  @mf
  E5:1.5 D5:0.5 C5:1 | A4:2 C5:1 | F5:1.5 E5:0.5 D5:1 | G5:3 |

drums:
  @soft
  repeat 4 { timpani:1 - - | }
""",
    },
    {
        "id": "rainy_paris_groove",
        "title": "Rainy Paris Brass & Keys",
        "bpm": 96,
        "time_sig": "4/4",
        "description": "Chill chord groove with Piano, Trumpet melody, and Drum kit pulse.",
        "sheet_code": """# Rainy Paris Brass & Keys
tempo 96
time 4/4

piano:
  @mf
  repeat 2 {
    [D4 F4 A4 C5]:2 ~ - | [G3 B3 D4 F4]:2 ~ - |
    [C4 E4 G4 B4]:2 ~ - | [A3 C4 E4 G4]:2 ~ - |
  }

trumpet:
  @bar 2
  @loud
  - A4:0.5 C5:0.5 E5:1 D5:1 | B4:1.5 G4:0.5 B4:2 |
  E5:1 tri(D5 C5 B4):1 A4:2 | G4:3 - |

drums:
  @mf
  repeat 4 {
    kick:0.5 hat:0.5 snare:0.5 hat:0.5 kick:0.5 hat:0.5 snare:0.5 hat:0.5 |
  }
""",
    },
]


def note_to_midi(token: str) -> int | None:
    """Convert pitch token (`C4`, `F#3`, `Bb5`) or drum token (`kick`, `snare`) to MIDI number."""
    t = (token or "").strip()
    if not t:
        return None
    low = t.lower()
    if low in _DRUM_TOKENS:
        return _DRUM_TOKENS[low]
    m = _NOTE_RE.match(t)
    if not m:
        return None
    letter, acc, oct_str = m.group(1).upper(), m.group(2), m.group(3)
    semi = _NOTE_SEMITONES[letter] + (1 if acc == "#" else (-1 if acc == "b" else 0))
    octave = int(oct_str)
    midi = (octave + 1) * 12 + semi
    return midi if 12 <= midi <= 108 else None


def midi_to_freq(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _parse_duration(dur_str: str | None) -> float:
    if not dur_str:
        return 1.0
    d = dur_str.strip().lower()
    if d in DURATION_ALIASES:
        return DURATION_ALIASES[d]
    try:
        v = float(d)
    except ValueError:
        return 1.0
    if not math.isfinite(v) or v <= 0:
        raise ValueError(f"Invalid note duration '{dur_str}'.")
    return max(0.0625, min(16.0, v))


def _check_repeat_depth(text: str) -> None:
    depth = 0
    for ch in text:
        if ch == "{":
            depth += 1
            if depth > MAX_REPEAT_DEPTH:
                raise ValueError(f"Repeat block nesting exceeds maximum depth of {MAX_REPEAT_DEPTH}.")
        elif ch == "}":
            depth = max(0, depth - 1)


def _expand_repeats(text: str) -> str:
    """Expand `repeat N { ... }` blocks safely with strict depth and expansion budgets."""
    if len(text) > MAX_EXPANDED_CHARS:
        raise ValueError(f"Sheet text exceeds maximum size of {MAX_EXPANDED_CHARS} characters.")
    _check_repeat_depth(text)
    pattern = re.compile(r"repeat\s+(\d+)\s*\{([^{}]*)\}", re.IGNORECASE)
    out = text
    for _ in range(MAX_REPEAT_PASSES):
        m = pattern.search(out)
        if not m:
            break
        raw_count = int(m.group(1))
        if raw_count < 1 or raw_count > 32:
            raise ValueError(f"Repeat count {raw_count} out of allowed range (1..32).")
        body = m.group(2)
        chunk = " " + body + " "
        projected_len = len(out) - (m.end() - m.start()) + len(chunk) * raw_count
        if projected_len > MAX_EXPANDED_CHARS:
            raise ValueError(
                f"Expanded repeat blocks exceed maximum allowed size ({MAX_EXPANDED_CHARS} chars)."
            )
        out = out[: m.start()] + chunk * raw_count + out[m.end() :]
    if pattern.search(out):
        raise ValueError("Too many repeat blocks in sheet.")
    return out


def _tokenize_track_body(body: str) -> list[str]:
    """Tokenize track body keeping chords `[C4 E4 G4]:2`, triplets `tri(...):1.5`, and `@bar 3` intact."""
    tokens: list[str] = []
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if ch.isspace() or ch == ",":
            i += 1
            continue
        if ch == "|":
            tokens.append("|")
            i += 1
            continue
        if ch == "[":
            end = body.find("]", i)
            if end == -1:
                break
            j = end + 1
            while j < n and not body[j].isspace() and body[j] != "|":
                j += 1
            tokens.append(body[i:j])
            i = j
            continue
        if body[i : i + 4].lower() == "tri(":
            end = body.find(")", i)
            if end == -1:
                break
            j = end + 1
            while j < n and not body[j].isspace() and body[j] != "|":
                j += 1
            tokens.append(body[i:j])
            i = j
            continue
        j = i
        while j < n and not body[j].isspace() and body[j] not in ("|", ","):
            j += 1
        tokens.append(body[i:j])
        i = j
    return tokens


def parse_juno_sheet(sheet_code: str, *, default_bpm: int = 96, default_time_sig: str = "4/4") -> dict[str, Any]:
    """Deterministically parse Juno Sheet Notation into timed note events across tracks/groups."""
    if len(sheet_code or "") > MAX_SHEET_CHARS:
        raise ValueError(f"Sheet code exceeds maximum length of {MAX_SHEET_CHARS} characters.")
    bpm = max(30, min(260, int(default_bpm or 96)))
    time_sig = default_time_sig if default_time_sig in ("4/4", "3/4", "6/8") else "4/4"
    beats_per_bar = 3.0 if time_sig == "3/4" else (3.0 if time_sig == "6/8" else 4.0)

    # Strip `#` and `//` comments line-by-line
    clean_lines: list[str] = []
    for raw in (sheet_code or "").splitlines():
        line = re.sub(r"(?:#|//).*$", "", raw).strip()
        if line:
            clean_lines.append(line)

    groups: dict[str, list[str]] = {}
    track_buffers: dict[str, list[str]] = {}
    current_track: str | None = None
    warnings: list[str] = []

    i = 0
    while i < len(clean_lines):
        line = clean_lines[i]
        m_tempo = re.match(r"^tempo\s+(\S+)$", line, re.IGNORECASE)
        if m_tempo:
            raw_bpm = m_tempo.group(1)
            try:
                f_bpm = float(raw_bpm)
            except ValueError as exc:
                raise ValueError(f"Invalid tempo value '{raw_bpm}'.") from exc
            if not math.isfinite(f_bpm) or f_bpm <= 0 or f_bpm > 1000:
                raise ValueError(f"Tempo value '{raw_bpm}' must be a finite number between 30 and 260.")
            bpm = max(30, min(260, int(round(f_bpm))))
            i += 1
            continue
        m_time = re.match(r"^time\s+(4/4|3/4|6/8)$", line, re.IGNORECASE)
        if m_time:
            time_sig = m_time.group(1)
            beats_per_bar = 3.0 if time_sig in ("3/4", "6/8") else 4.0
            i += 1
            continue
        m_group = re.match(r"^group\s+([A-Za-z_][A-Za-z0-9_-]*)\s*\{([^}]*)\}$", line, re.IGNORECASE)
        if m_group:
            gname = m_group.group(1).strip()
            members: list[str] = []
            for raw_inst in re.split(r"[,\s]+", m_group.group(2).strip()):
                if not raw_inst:
                    continue
                mapped = INSTRUMENT_ALIASES.get(raw_inst.lower())
                if mapped and mapped not in members:
                    members.append(mapped)
                elif not mapped:
                    warnings.append(f"Unknown instrument '{raw_inst}' in group '{gname}'.")
            if members:
                if gname not in groups and len(groups) >= MAX_GROUPS:
                    raise ValueError(f"Sheet exceeds maximum allowed {MAX_GROUPS} instrument groups.")
                groups[gname] = members
            i += 1
            continue
        m_track = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:(.*)$", line)
        if m_track:
            header = m_track.group(1).strip()
            rest = m_track.group(2).strip()
            if header in groups or header.lower() in INSTRUMENT_ALIASES:
                current_track = header
                if current_track not in track_buffers and len(track_buffers) >= MAX_TRACKS:
                    raise ValueError(f"Sheet exceeds maximum allowed {MAX_TRACKS} tracks.")
                track_buffers.setdefault(current_track, [])
                if rest:
                    track_buffers[current_track].append(rest)
                i += 1
                continue
        if current_track is None:
            # Allow simple bare note sheets to default directly to `piano`
            current_track = "piano"
            track_buffers.setdefault("piano", [])
        track_buffers[current_track].append(line)
        i += 1

    events: list[dict[str, Any]] = []
    tracks_meta: list[dict[str, Any]] = []
    max_beat = 0.0
    total_expanded_chars = 0

    for track_name, lines in track_buffers.items():
        if track_name in groups:
            inst_list = list(groups[track_name])
            is_group = True
        else:
            inst_list = [INSTRUMENT_ALIASES.get(track_name.lower(), "piano")]
            is_group = False

        expanded = _expand_repeats(" ".join(lines))
        total_expanded_chars += len(expanded)
        if total_expanded_chars > MAX_TOTAL_EXPANDED_CHARS:
            raise ValueError(
                f"Total expanded sheet exceeds global budget ({MAX_TOTAL_EXPANDED_CHARS} chars across all tracks)."
            )
        tokens = _tokenize_track_body(expanded)

        cursor = 0.0
        velocity = 0.78
        last_events: list[dict[str, Any]] = []
        track_note_count = 0

        t_idx = 0
        while t_idx < len(tokens):
            tok = tokens[t_idx]
            t_idx += 1

            if tok == "|":
                continue

            if tok.lower() == "@bar":
                if t_idx < len(tokens):
                    raw_bar = tokens[t_idx]
                    t_idx += 1
                    try:
                        bar_num = float(raw_bar)
                    except ValueError as exc:
                        raise ValueError(f"Invalid @bar value '{raw_bar}'.") from exc
                    if not math.isfinite(bar_num) or bar_num < 1.0 or bar_num > MAX_BAR:
                        raise ValueError(f"@bar value '{raw_bar}' must be finite and between 1 and {int(MAX_BAR)}.")
                    cursor = max(0.0, (bar_num - 1.0) * beats_per_bar)
                    if cursor > MAX_TOTAL_BEATS:
                        raise ValueError(f"Sheet position exceeds maximum allowed length ({int(MAX_TOTAL_BEATS)} beats).")
                    last_events = []
                continue

            if tok.startswith("@"):
                dyn_key = tok[1:].lower()
                if dyn_key in DYNAMICS_MAP:
                    velocity = DYNAMICS_MAP[dyn_key]
                elif dyn_key.startswith("bar"):
                    num_part = dyn_key[3:]
                    try:
                        bar_num = float(num_part)
                    except ValueError as exc:
                        raise ValueError(f"Invalid @bar value '{tok}'.") from exc
                    if not math.isfinite(bar_num) or bar_num < 1.0 or bar_num > MAX_BAR:
                        raise ValueError(f"@bar value '{tok}' must be finite and between 1 and {int(MAX_BAR)}.")
                    cursor = max(0.0, (bar_num - 1.0) * beats_per_bar)
                    if cursor > MAX_TOTAL_BEATS:
                        raise ValueError(f"Sheet position exceeds maximum allowed length ({int(MAX_TOTAL_BEATS)} beats).")
                    last_events = []
                continue

            # Sustain hold (`~` or `~:0.5`)
            if tok.startswith("~"):
                dur = _parse_duration(tok.split(":", 1)[1] if ":" in tok else None)
                for ev in last_events:
                    ev["duration_beats"] = round(ev["duration_beats"] + dur, 4)
                cursor += dur
                if cursor > MAX_TOTAL_BEATS:
                    raise ValueError(f"Sheet length exceeds maximum allowed {int(MAX_TOTAL_BEATS)} beats.")
                max_beat = max(max_beat, cursor)
                continue

            # Rest (`-` or `-:2` or `r:1`)
            if tok.startswith("-") or tok.lower() == "r" or tok.lower().startswith("r:"):
                dur = _parse_duration(tok.split(":", 1)[1] if ":" in tok else None)
                cursor += dur
                if cursor > MAX_TOTAL_BEATS:
                    raise ValueError(f"Sheet length exceeds maximum allowed {int(MAX_TOTAL_BEATS)} beats.")
                last_events = []
                max_beat = max(max_beat, cursor)
                continue

            # Triplet `tri(C4 D4 E4)` or `tri(C4 D4 E4):2`
            if tok.lower().startswith("tri("):
                close_p = tok.find(")")
                inner = tok[4:close_p] if close_p != -1 else ""
                dur_part = tok[close_p + 2 :] if close_p != -1 and close_p + 1 < len(tok) and tok[close_p + 1] == ":" else None
                total_dur = _parse_duration(dur_part)
                sub_notes = [p.strip() for p in re.split(r"[\s,]+", inner.strip()) if p.strip()]
                if sub_notes:
                    step = total_dur / len(sub_notes)
                    for sn in sub_notes:
                        if sn == "-":
                            cursor += step
                            continue
                        midi = note_to_midi(sn)
                        if midi is not None:
                            created: list[dict[str, Any]] = []
                            for inst in inst_list:
                                if len(events) >= MAX_EVENTS:
                                    raise ValueError(f"Sheet exceeds maximum allowed {MAX_EVENTS} note events.")
                                ev = {
                                    "track": track_name,
                                    "instrument": inst,
                                    "note": sn,
                                    "midi": midi,
                                    "start_beat": round(cursor, 4),
                                    "duration_beats": round(step, 4),
                                    "velocity": velocity,
                                }
                                events.append(ev)
                                created.append(ev)
                                track_note_count += 1
                            last_events = created
                        cursor += step
                    if cursor > MAX_TOTAL_BEATS:
                        raise ValueError(f"Sheet length exceeds maximum allowed {int(MAX_TOTAL_BEATS)} beats.")
                    max_beat = max(max_beat, cursor)
                continue

            # Chord `[C4 E4 G4]:2`
            if tok.startswith("["):
                close_b = tok.find("]")
                inner = tok[1:close_b] if close_b != -1 else ""
                dur_part = tok[close_b + 2 :] if close_b != -1 and close_b + 1 < len(tok) and tok[close_b + 1] == ":" else None
                dur = _parse_duration(dur_part)
                chord_notes = [p.strip() for p in re.split(r"[\s,]+", inner.strip()) if p.strip()]
                created = []
                for cn in chord_notes:
                    midi = note_to_midi(cn)
                    if midi is not None:
                        for inst in inst_list:
                            if len(events) >= MAX_EVENTS:
                                raise ValueError(f"Sheet exceeds maximum allowed {MAX_EVENTS} note events.")
                            ev = {
                                "track": track_name,
                                "instrument": inst,
                                "note": cn,
                                "midi": midi,
                                "start_beat": round(cursor, 4),
                                "duration_beats": round(dur, 4),
                                "velocity": velocity,
                            }
                            events.append(ev)
                            created.append(ev)
                            track_note_count += 1
                last_events = created
                cursor += dur
                if cursor > MAX_TOTAL_BEATS:
                    raise ValueError(f"Sheet length exceeds maximum allowed {int(MAX_TOTAL_BEATS)} beats.")
                max_beat = max(max_beat, cursor)
                continue

            # Single note or drum (`C4`, `F#4:1.5`, `kick:0.5`)
            note_part, dur_part = (tok.split(":", 1) + [None])[:2] if ":" in tok else (tok, None)
            dur = _parse_duration(dur_part)
            midi = note_to_midi(note_part)
            if midi is None:
                warnings.append(f"Skipped unrecognized token '{tok}' in track '{track_name}'.")
                continue
            created = []
            for inst in inst_list:
                if len(events) >= MAX_EVENTS:
                    raise ValueError(f"Sheet exceeds maximum allowed {MAX_EVENTS} note events.")
                ev = {
                    "track": track_name,
                    "instrument": inst,
                    "note": note_part,
                    "midi": midi,
                    "start_beat": round(cursor, 4),
                    "duration_beats": round(dur, 4),
                    "velocity": velocity,
                }
                events.append(ev)
                created.append(ev)
                track_note_count += 1
            last_events = created
            cursor += dur
            if cursor > MAX_TOTAL_BEATS:
                raise ValueError(f"Sheet length exceeds maximum allowed {int(MAX_TOTAL_BEATS)} beats.")
            max_beat = max(max_beat, cursor)

        tracks_meta.append(
            {
                "name": track_name,
                "instruments": inst_list,
                "is_group": is_group,
                "note_count": track_note_count,
            }
        )

    events.sort(key=lambda e: (e["start_beat"], e["midi"]))
    total_bars = max(1, int(math.ceil(max_beat / beats_per_bar))) if max_beat > 0 else 1
    duration_seconds = round((max_beat / bpm) * 60.0, 2) if max_beat > 0 else 0.0

    return {
        "bpm": bpm,
        "time_sig": time_sig,
        "beats_per_bar": beats_per_bar,
        "total_beats": round(max_beat, 4),
        "total_bars": total_bars,
        "duration_seconds": duration_seconds,
        "groups": groups,
        "tracks": tracks_meta,
        "events": events,
        "note_count": len(events),
        "warnings": warnings,
        "used_ai": False,
    }


def _synth_sample(inst: str, freq: float, t: float, dur: float, midi: int) -> float:
    """Pure-Python harmonic timbre & ADSR envelope for offline `.wav` export."""
    if inst == "drums":
        if midi == 36:  # Kick
            f = 130.0 * math.exp(-t * 24.0) + 46.0
            return math.sin(2.0 * math.pi * f * t) * math.exp(-t * 14.0)
        if midi == 38:  # Snare
            noise = math.sin(t * 17903.0) * math.cos(t * 9137.0)
            body = math.sin(2.0 * math.pi * 185.0 * t)
            return (0.65 * noise + 0.35 * body) * math.exp(-t * 20.0)
        if midi == 42:  # Hi-hat
            noise = math.sin(t * 27109.0) * math.sin(t * 14321.0)
            return noise * math.exp(-t * 48.0) * 0.55
        # Timpani / Tom
        f = 92.0 * math.exp(-t * 5.0) + 74.0
        return (0.8 * math.sin(2.0 * math.pi * f * t) + 0.2 * math.sin(3.0 * math.pi * f * t)) * math.exp(-t * 4.5)

    # Melodic envelopes & harmonic recipes
    w = 2.0 * math.pi * freq * t
    if inst == "piano":
        env = min(1.0, t / 0.008) * math.exp(-t * 2.4)
        if t > dur:
            env *= math.exp(-(t - dur) * 14.0)
        return env * (0.62 * math.sin(w) + 0.24 * math.sin(2 * w) + 0.10 * math.sin(3 * w) + 0.04 * math.sin(4 * w))

    if inst in ("violin", "viola", "cello"):
        att = min(1.0, t / 0.09)
        rel = math.exp(-(t - dur) * 9.0) if t > dur else 1.0
        vib = 1.0 + 0.004 * math.sin(2.0 * math.pi * 5.2 * t)
        wv = w * vib
        return att * rel * (0.52 * math.sin(wv) + 0.26 * math.sin(2 * wv) + 0.14 * math.sin(3 * wv) + 0.08 * math.sin(4 * wv))

    if inst == "flute":
        att = min(1.0, t / 0.05)
        rel = math.exp(-(t - dur) * 12.0) if t > dur else 1.0
        return att * rel * (0.82 * math.sin(w) + 0.14 * math.sin(2 * w) + 0.04 * math.sin(3 * w))

    if inst == "clarinet":
        att = min(1.0, t / 0.03)
        rel = math.exp(-(t - dur) * 11.0) if t > dur else 1.0
        return att * rel * (0.66 * math.sin(w) + 0.22 * math.sin(3 * w) + 0.10 * math.sin(5 * w))

    # Trumpet (bright brassy partials)
    att = min(1.0, t / 0.04)
    rel = math.exp(-(t - dur) * 10.0) if t > dur else 1.0
    return att * rel * (0.45 * math.sin(w) + 0.28 * math.sin(2 * w) + 0.17 * math.sin(3 * w) + 0.10 * math.sin(4 * w))


def render_sheet_to_wav_bytes(
    sheet_code: str,
    *,
    bpm: int | None = None,
    time_sig: str = "4/4",
    mixer: dict[str, dict[str, Any]] | None = None,
    sample_rate: int = 22050,
) -> tuple[bytes, dict[str, Any]]:
    """Render parsed Juno Sheet Notation into offline stereo 16-bit PCM `.wav` bytes."""
    parsed = parse_juno_sheet(sheet_code, default_bpm=bpm or 96, default_time_sig=time_sig)
    eff_bpm = int(bpm) if bpm else int(parsed["bpm"])
    sec_per_beat = 60.0 / max(30, min(260, eff_bpm))
    mix_cfg = mixer or {}

    any_solo = any(bool(v.get("solo")) for v in mix_cfg.values() if isinstance(v, dict))
    total_sec = min(180.0, max(1.0, parsed["total_beats"] * sec_per_beat + 1.1))
    num_frames = int(total_sec * sample_rate)

    # Pre-check mixer numeric values and total synthesis sample-op budget before rendering
    synth_ops = 0
    render_items: list[tuple[str, float, float, int, int, int, float, float]] = []
    for ev in parsed["events"]:
        tcfg = mix_cfg.get(ev["track"], {}) if isinstance(mix_cfg, dict) else {}
        if not isinstance(tcfg, dict):
            tcfg = {}
        if tcfg.get("muted"):
            continue
        if any_solo and not tcfg.get("solo"):
            continue

        vol = float(tcfg.get("volume", 0.85))
        pan_raw = float(tcfg.get("pan", 0.0))
        if not math.isfinite(vol) or not math.isfinite(pan_raw):
            raise ValueError("Mixer volume and pan must be finite numbers.")
        pan = max(-1.0, min(1.0, pan_raw))
        gain = max(0.0, min(1.5, vol)) * float(ev["velocity"]) * 0.28
        g_l = gain * math.sqrt(0.5 * (1.0 - pan))
        g_r = gain * math.sqrt(0.5 * (1.0 + pan))

        start_s = float(ev["start_beat"]) * sec_per_beat
        dur_s = max(0.06, float(ev["duration_beats"]) * sec_per_beat)
        tail_s = 0.45 if ev["instrument"] != "drums" else 0.35
        start_i = max(0, int(start_s * sample_rate))
        end_i = min(num_frames, int((start_s + dur_s + tail_s) * sample_rate))
        if end_i <= start_i:
            continue
        synth_ops += end_i - start_i
        if synth_ops > MAX_SYNTH_OPS:
            raise ValueError("Composition exceeds offline WAV synthesis CPU budget; reduce note density or length.")
        render_items.append(
            (str(ev["instrument"]), midi_to_freq(int(ev["midi"])), dur_s, int(ev["midi"]), start_i, end_i, g_l, g_r)
        )

    left_buf = [0.0] * num_frames
    right_buf = [0.0] * num_frames

    for inst, freq, dur_s, midi, start_i, end_i, g_l, g_r in render_items:
        for idx in range(start_i, end_i):
            t = (idx - start_i) / sample_rate
            s = _synth_sample(inst, freq, t, dur_s, midi)
            left_buf[idx] += s * g_l
            right_buf[idx] += s * g_r

    # Soft tanh limiter + 16-bit stereo PCM framing
    pcm = bytearray(num_frames * 4)
    pack_into = struct.pack_into
    for i in range(num_frames):
        lv = int(max(-32767, min(32767, math.tanh(left_buf[i]) * 30000.0)))
        rv = int(max(-32767, min(32767, math.tanh(right_buf[i]) * 30000.0)))
        pack_into("<hh", pcm, i * 4, lv, rv)

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return out.getvalue(), parsed


def safe_wav_filename(title: str) -> str:
    base = _SAFE_WAV_RE.sub("", (title or "juno_composition").strip()).strip(" .")
    if not base:
        base = "juno_composition"
    return f"{base[:72]}.wav"


def safe_musicxml_filename(title: str) -> str:
    base = _SAFE_WAV_RE.sub("", (title or "juno_score").strip()).strip(" .")
    if not base:
        base = "juno_score"
    return f"{base[:72]}.musicxml"


# ---------------------------------------------------------------------------
# Row-by-Row Orchestration Model <-> Juno Sheet Notation Sync
# ---------------------------------------------------------------------------

def normalize_orchestra_rows(raw_rows: Any, *, min_bars: int = 4) -> list[dict[str, Any]]:
    if not isinstance(raw_rows, list):
        return []
    out: list[dict[str, Any]] = []
    max_bars = max(1, int(min_bars))
    for item in raw_rows:
        if isinstance(item, dict) and isinstance(item.get("bars"), list):
            max_bars = max(max_bars, len(item["bars"]))
    max_bars = min(64, max_bars)
    for idx, item in enumerate(raw_rows[:32]):
        if not isinstance(item, dict):
            continue
        inst_raw = str(item.get("instrument", "piano")).strip().lower()
        inst = INSTRUMENT_ALIASES.get(inst_raw, "piano")
        meta = INSTRUMENT_META.get(inst, INSTRUMENT_META["piano"])
        sec = str(item.get("section", meta["section"])).strip().lower()
        if sec not in VALID_SECTIONS:
            sec = str(meta["section"])
        name = _XML_CTRL_RE.sub("", str(item.get("name", meta["label"]))).strip() or str(meta["label"])
        row_id = str(item.get("id", f"row_{idx + 1}")).strip() or f"row_{idx + 1}"
        bars_raw = item.get("bars", [])
        bars = [_sanitize_bar_cell(b) for b in (bars_raw if isinstance(bars_raw, list) else [])]
        while len(bars) < max_bars:
            bars.append("")
        out.append(
            {
                "id": row_id,
                "name": name[:60],
                "instrument": inst,
                "section": sec,
                "bars": bars[:max_bars],
            }
        )
    return out


def rows_to_sheet_code(
    rows: list[dict[str, Any]],
    *,
    bpm: int = 96,
    time_sig: str = "4/4",
) -> str:
    """Compile structured row-by-row orchestration cells into clean Juno Sheet Notation."""
    norm = normalize_orchestra_rows(rows, min_bars=1)
    safe_bpm = max(30, min(260, int(bpm or 96)))
    safe_ts = time_sig if time_sig in ("4/4", "3/4", "6/8") else "4/4"
    beats_per_bar = 4 if safe_ts == "4/4" else 3
    lines: list[str] = [f"tempo {safe_bpm}", f"time {safe_ts}", ""]

    used_names: dict[str, int] = {}
    for r in norm:
        inst = r["instrument"]
        base_track = re.sub(r"[^A-Za-z0-9_]+", "_", r["name"]).strip("_") or inst
        # If the user gave a custom label different from the canonical instrument name, declare a 1-item group
        key_low = base_track.lower()
        count = used_names.get(key_low, 0) + 1
        used_names[key_low] = count
        track_id = base_track if count == 1 else f"{base_track}_{count}"
        if track_id.lower() not in INSTRUMENT_ALIASES:
            lines.append(f"group {track_id} {{ {inst} }}")

        lines.append(f"{track_id}:")
        bar_chunks: list[str] = []
        for b_idx, cell in enumerate(r["bars"], start=1):
            content = _sanitize_bar_cell(cell)
            if content:
                bar_chunks.append(f"@bar {b_idx} {content} |")
            else:
                bar_chunks.append(f"@bar {b_idx} -:{beats_per_bar} |")
        lines.append("  " + " ".join(bar_chunks))
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def sheet_code_to_rows_with_meta(
    sheet_code: str,
    *,
    bpm: int = 96,
    time_sig: str = "4/4",
) -> dict[str, Any]:
    """Convert parsed Juno Sheet Notation into row-by-row bar cells plus truncation metadata (V2-M-05)."""
    parsed = parse_juno_sheet(sheet_code, default_bpm=bpm, default_time_sig=time_sig)
    bpb = float(parsed["beats_per_bar"])
    raw_bars = int(math.ceil(max(bpb, float(parsed["total_beats"])) / bpb))
    total_bars = max(4, min(MAX_GRID_BARS, raw_bars))
    truncated = False
    warnings: list[str] = list(parsed.get("warnings") or [])
    if raw_bars > MAX_GRID_BARS:
        truncated = True
        warnings.append(
            f"Row-by-row grid displays up to {MAX_GRID_BARS} bars; notes after bar {MAX_GRID_BARS} remain in Sheet Code."
        )

    # Group events by (track, instrument) so orchestral groups become clear individual instrument rows
    row_map: dict[tuple[str, str], dict[str, Any]] = {}
    ordered_keys: list[tuple[str, str]] = []

    for tr in parsed["tracks"]:
        tr_name = str(tr["name"])
        for inst in tr["instruments"]:
            key = (tr_name, str(inst))
            if key not in row_map:
                meta = INSTRUMENT_META.get(str(inst), INSTRUMENT_META["piano"])
                display_name = (
                    meta["label"]
                    if tr_name.lower() in INSTRUMENT_ALIASES or len(tr["instruments"]) > 1
                    else tr_name
                )
                row_map[key] = {
                    "id": f"row_{len(ordered_keys) + 1}_{inst}",
                    "name": display_name,
                    "instrument": str(inst),
                    "section": str(meta["section"]),
                    "events_by_bar": {b: [] for b in range(total_bars)},
                }
                ordered_keys.append(key)

    dropped_count = 0
    for ev in parsed["events"]:
        key = (str(ev["track"]), str(ev["instrument"]))
        if key not in row_map:
            continue
        b_idx = int(math.floor((float(ev["start_beat"]) + 1e-6) / bpb))
        if 0 <= b_idx < total_bars:
            row_map[key]["events_by_bar"][b_idx].append(ev)
        elif b_idx >= total_bars:
            dropped_count += 1

    if dropped_count > 0:
        truncated = True
        if not any(f"{MAX_GRID_BARS} bars" in w for w in warnings):
            warnings.append(f"{dropped_count} note events beyond bar {MAX_GRID_BARS} were omitted from the grid.")

    rows_out: list[dict[str, Any]] = []
    for key in ordered_keys:
        entry = row_map[key]
        bars_str: list[str] = []
        for b_idx in range(total_bars):
            evs = sorted(entry["events_by_bar"][b_idx], key=lambda e: (float(e["start_beat"]), int(e["midi"])))
            if not evs:
                bars_str.append("")
                continue
            bar_start = b_idx * bpb
            cursor = bar_start
            tokens: list[str] = []
            idx = 0
            while idx < len(evs):
                st = float(evs[idx]["start_beat"])
                if st - cursor > 0.06:
                    gap = round(st - cursor, 2)
                    tokens.append("-" if abs(gap - 1.0) < 0.02 else f"-:{gap:g}")
                    cursor = st
                cluster = [evs[idx]]
                idx += 1
                while idx < len(evs) and abs(float(evs[idx]["start_beat"]) - st) < 0.03:
                    cluster.append(evs[idx])
                    idx += 1
                dur = round(max(0.25, float(cluster[0]["duration_beats"])), 2)
                dur_sfx = "" if abs(dur - 1.0) < 0.02 else f":{dur:g}"
                if len(cluster) > 1:
                    notes_joined = " ".join(str(c["note"]) for c in cluster)
                    tokens.append(f"[{notes_joined}]{dur_sfx}")
                else:
                    tokens.append(f"{cluster[0]['note']}{dur_sfx}")
                cursor = max(cursor, st + dur)
            bars_str.append(" ".join(tokens))
        rows_out.append(
            {
                "id": entry["id"],
                "name": entry["name"],
                "instrument": entry["instrument"],
                "section": entry["section"],
                "bars": bars_str,
            }
        )
    return {"rows": rows_out, "truncated": truncated, "warnings": warnings}


def sheet_code_to_rows(
    sheet_code: str,
    *,
    bpm: int = 96,
    time_sig: str = "4/4",
) -> list[dict[str, Any]]:
    """Convert parsed Juno Sheet Notation into vertically aligned row-by-row bar cells."""
    return sheet_code_to_rows_with_meta(sheet_code, bpm=bpm, time_sig=time_sig)["rows"]


# ---------------------------------------------------------------------------
# MuseScore Studio–Compatible MusicXML 4.0 Generator (100% Offline, Pure Python)
# ---------------------------------------------------------------------------

_XML_DIVISIONS = 12  # Exact integer subdivision for whole(48), half(24), quarter(12), 8th(6), 16th(3), triplet 8th(4)
_MIDI_STEP_ALTER: tuple[tuple[str, int], ...] = (
    ("C", 0),
    ("C", 1),
    ("D", 0),
    ("D", 1),
    ("E", 0),
    ("F", 0),
    ("F", 1),
    ("G", 0),
    ("G", 1),
    ("A", 0),
    ("A", 1),
    ("B", 0),
)
_DRUM_DISPLAY_PITCH: dict[int, tuple[str, int]] = {
    36: ("F", 4),  # kick
    38: ("C", 5),  # snare
    42: ("G", 5),  # hihat
    45: ("A", 4),  # timpani/tom
    49: ("A", 5),  # crash
}

# Ordered (ticks, type_name, dots) decomposition table for divisions=12
_DURATION_ATOMS: tuple[tuple[int, str, int], ...] = (
    (48, "whole", 0),
    (36, "half", 1),
    (24, "half", 0),
    (18, "quarter", 1),
    (12, "quarter", 0),
    (9, "eighth", 1),
    (6, "eighth", 0),
    (4, "eighth", 0),   # triplet eighth approximation (duration=4)
    (3, "16th", 0),
    (2, "16th", 0),
    (1, "32nd", 0),
)


def _decompose_ticks(total_ticks: int) -> list[tuple[int, str, int]]:
    rem = max(1, int(total_ticks))
    pieces: list[tuple[int, str, int]] = []
    for ticks, ntype, dots in _DURATION_ATOMS:
        while rem >= ticks:
            pieces.append((ticks, ntype, dots))
            rem -= ticks
    return pieces or [(1, "32nd", 0)]


def _midi_to_pitch_xml(midi: int, *, is_percussion: bool = False) -> str:
    if is_percussion:
        step, octave = _DRUM_DISPLAY_PITCH.get(int(midi), ("C", 5))
        return f"<unpitched><display-step>{step}</display-step><display-octave>{octave}</display-octave></unpitched>"
    m = max(12, min(120, int(midi)))
    step, alter = _MIDI_STEP_ALTER[m % 12]
    octave = (m // 12) - 1
    alter_xml = f"<alter>{alter}</alter>" if alter else ""
    return f"<pitch><step>{step}</step>{alter_xml}<octave>{octave}</octave></pitch>"


def generate_musicxml_4(
    sheet_code: str,
    *,
    title: str = "Juno Pocket Orchestra",
    bpm: int | None = None,
    time_sig: str = "4/4",
    rows: list[dict[str, Any]] | None = None,
    part_filter: str | None = None,
) -> dict[str, Any]:
    """Generate MuseScore Studio–compatible MusicXML 4.0 `<score-partwise version="4.0">` XML."""
    effective_sheet = sheet_code
    norm_rows = normalize_orchestra_rows(rows, min_bars=1) if rows else []
    if norm_rows and not (sheet_code or "").strip():
        effective_sheet = rows_to_sheet_code(norm_rows, bpm=bpm or 96, time_sig=time_sig)

    parsed = parse_juno_sheet(effective_sheet, default_bpm=bpm or 96, default_time_sig=time_sig)
    resolved_bpm = int(bpm) if bpm is not None else int(parsed["bpm"])
    resolved_ts = parsed["time_sig"]
    ts_beats, ts_beat_type = (4, 4) if resolved_ts == "4/4" else ((3, 4) if resolved_ts == "3/4" else (6, 8))
    beats_per_bar = float(parsed["beats_per_bar"])
    measure_ticks = int(round(beats_per_bar * _XML_DIVISIONS))
    raw_measure_count = int(math.ceil(max(beats_per_bar, float(parsed["total_beats"])) / beats_per_bar))
    measure_count = max(1, min(MAX_XML_MEASURES, raw_measure_count))
    xml_warnings: list[str] = list(parsed.get("warnings") or [])
    truncated = raw_measure_count > MAX_XML_MEASURES
    if truncated:
        xml_warnings.append(
            f"MusicXML engraving is capped at {MAX_XML_MEASURES} measures; notes after bar {MAX_XML_MEASURES} were truncated."
        )

    # Build ordered list of parts with section metadata
    section_order_map = {s["id"]: s["order"] for s in ORCHESTRA_SECTIONS}
    section_symbol_map = {s["id"]: s["symbol"] for s in ORCHESTRA_SECTIONS}
    section_label_map = {s["id"]: s["label"] for s in ORCHESTRA_SECTIONS}

    # Map row sections if provided
    row_section_lookup: dict[tuple[str, str], str] = {}
    for r in norm_rows:
        row_section_lookup[(r["name"].lower(), r["instrument"])] = r["section"]

    parts: list[dict[str, Any]] = []
    seen_parts: set[tuple[str, str]] = set()
    for tr in parsed["tracks"]:
        tr_name = str(tr["name"])
        for inst in tr["instruments"]:
            key = (tr_name, str(inst))
            if key in seen_parts:
                continue
            seen_parts.add(key)
            meta = INSTRUMENT_META.get(str(inst), INSTRUMENT_META["piano"])
            display_name = (
                meta["label"]
                if tr_name.lower() in INSTRUMENT_ALIASES or len(tr["instruments"]) > 1
                else tr_name
            )
            sec = row_section_lookup.get((display_name.lower(), str(inst)), str(meta["section"]))
            parts.append(
                {
                    "id": "",
                    "track": tr_name,
                    "instrument": str(inst),
                    "name": display_name,
                    "abbr": str(meta["abbr"]),
                    "section": sec,
                    "clef": meta["clef"],
                    "midi_program": int(meta["midi_program"]),
                }
            )

    if not parts:
        meta = INSTRUMENT_META["piano"]
        parts.append(
            {
                "id": "P1",
                "track": "piano",
                "instrument": "piano",
                "name": "Piano",
                "abbr": "Pno.",
                "section": "keys",
                "clef": meta["clef"],
                "midi_program": 1,
            }
        )

    # Sort parts cleanly by orchestral section so `<part-group>` brackets wrap contiguous sections
    parts.sort(key=lambda p: section_order_map.get(p["section"], 99))

    all_part_names = [p["name"] for p in parts]
    if part_filter and part_filter.strip() and part_filter.strip().lower() != "all":
        pf = part_filter.strip().lower()
        filtered = [p for p in parts if p["name"].lower() == pf or p["track"].lower() == pf or p["instrument"].lower() == pf]
        if filtered:
            parts = filtered

    # Hard global score caps to prevent multi-track CPU/RAM amplification DoS (V2-H-02)
    if len(parts) > MAX_XML_PARTS:
        raise ValueError(f"Score exceeds maximum allowed {MAX_XML_PARTS} parts for MusicXML export.")
    if len(parts) * measure_count > MAX_XML_PART_MEASURES:
        raise ValueError(
            f"Score size ({len(parts)} parts × {measure_count} measures) exceeds MusicXML budget ({MAX_XML_PART_MEASURES} part-measures)."
        )

    for idx, p in enumerate(parts, start=1):
        p["id"] = f"P{idx}"

    # Group events per part
    part_events: dict[str, list[dict[str, Any]]] = {p["id"]: [] for p in parts}
    key_to_part_ids: dict[tuple[str, str], list[str]] = {}
    for p in parts:
        key_to_part_ids.setdefault((p["track"], p["instrument"]), []).append(p["id"])

    for ev in parsed["events"]:
        pids = key_to_part_ids.get((str(ev["track"]), str(ev["instrument"])), [])
        for pid in pids:
            part_events[pid].append(ev)

    # Assemble `<part-list>` with `<part-group>` orchestral brackets
    part_list_lines: list[str] = ["  <part-list>"]
    group_num = 0
    idx = 0
    while idx < len(parts):
        sec = parts[idx]["section"]
        j = idx
        while j < len(parts) and parts[j]["section"] == sec:
            j += 1
        sec_parts = parts[idx:j]
        group_num += 1
        sym = section_symbol_map.get(sec, "bracket")
        sec_label = section_label_map.get(sec, sec.title())
        part_list_lines.append(f'    <part-group number="{group_num}" type="start">')
        part_list_lines.append(f"      <group-name>{_xml_text(sec_label)}</group-name>")
        part_list_lines.append(f"      <group-symbol>{sym}</group-symbol>")
        part_list_lines.append("      <group-barline>yes</group-barline>")
        part_list_lines.append("    </part-group>")
        for p in sec_parts:
            part_list_lines.append(f'    <score-part id="{p["id"]}">')
            part_list_lines.append(f"      <part-name>{_xml_text(p['name'])}</part-name>")
            part_list_lines.append(f"      <part-abbreviation>{_xml_text(p['abbr'])}</part-abbreviation>")
            part_list_lines.append(f'      <score-instrument id="{p["id"]}-I1">')
            part_list_lines.append(f"        <instrument-name>{_xml_text(p['name'])}</instrument-name>")
            part_list_lines.append("      </score-instrument>")
            part_list_lines.append(f'      <midi-instrument id="{p["id"]}-I1">')
            part_list_lines.append(f"        <midi-channel>{10 if p['instrument'] == 'drums' else min(16, group_num)}</midi-channel>")
            part_list_lines.append(f"        <midi-program>{p['midi_program']}</midi-program>")
            part_list_lines.append("      </midi-instrument>")
            part_list_lines.append("    </score-part>")
        part_list_lines.append(f'    <part-group number="{group_num}" type="stop"/>')
        idx = j
    part_list_lines.append("  </part-list>")

    # Assemble `<part>` measures
    parts_xml: list[str] = []
    for p in parts:
        is_perc = p["instrument"] == "drums"
        clef_sign, clef_line = p["clef"]
        # Split all note events cleanly across bar boundaries
        # bar_slices[m_idx] -> list of (offset_in_bar, dur_ticks, midi, tie_start, tie_stop)
        bar_slices: list[list[tuple[int, int, int, bool, bool]]] = [[] for _ in range(measure_count)]
        for ev in part_events[p["id"]]:
            start_tick = max(0, int(round(float(ev["start_beat"]) * _XML_DIVISIONS)))
            dur_tick = max(1, int(round(float(ev["duration_beats"]) * _XML_DIVISIONS)))
            midi = int(ev["midi"])
            cur = start_tick
            rem = dur_tick
            first_slice = True
            while rem > 0:
                m_idx = cur // measure_ticks
                if m_idx >= measure_count:
                    break
                offset = cur % measure_ticks
                room = measure_ticks - offset
                take = min(rem, room)
                tie_start = rem > take
                tie_stop = not first_slice
                bar_slices[m_idx].append((offset, take, midi, tie_start, tie_stop))
                cur += take
                rem -= take
                first_slice = False

        p_lines: list[str] = [f'  <part id="{p["id"]}">']
        for m_idx in range(measure_count):
            p_lines.append(f'    <measure number="{m_idx + 1}">')
            if m_idx == 0:
                p_lines.append("      <attributes>")
                p_lines.append(f"        <divisions>{_XML_DIVISIONS}</divisions>")
                p_lines.append("        <key><fifths>0</fifths></key>")
                p_lines.append(f"        <time><beats>{ts_beats}</beats><beat-type>{ts_beat_type}</beat-type></time>")
                p_lines.append(f"        <clef><sign>{clef_sign}</sign><line>{clef_line}</line></clef>")
                p_lines.append("      </attributes>")
                p_lines.append('      <direction placement="above">')
                p_lines.append("        <direction-type>")
                p_lines.append("          <metronome>")
                p_lines.append("            <beat-unit>quarter</beat-unit>")
                p_lines.append(f"            <per-minute>{resolved_bpm}</per-minute>")
                p_lines.append("          </metronome>")
                p_lines.append("        </direction-type>")
                p_lines.append(f'        <sound tempo="{resolved_bpm}"/>')
                p_lines.append("      </direction>")

            slices = sorted(bar_slices[m_idx], key=lambda s: (s[0], s[2]))
            cursor_tick = 0

            def _emit_rest(gap_ticks: int) -> None:
                for rt, rtype, rdots in _decompose_ticks(gap_ticks):
                    dot_xml = "<dot/>" * rdots
                    p_lines.append(
                        f"      <note><rest/><duration>{rt}</duration><voice>1</voice><type>{rtype}</type>{dot_xml}</note>"
                    )

            s_i = 0
            while s_i < len(slices):
                off, dur, _midi, _ts, _te = slices[s_i]
                if off < cursor_tick:
                    # Skip overlapping voice start to keep single-voice duration sum exact
                    s_i += 1
                    continue
                if off > cursor_tick:
                    _emit_rest(off - cursor_tick)
                    cursor_tick = off

                # Gather all simultaneous notes at this exact offset into a chord
                chord_group = [slices[s_i]]
                s_i += 1
                while s_i < len(slices) and slices[s_i][0] == off:
                    chord_group.append(slices[s_i])
                    s_i += 1

                # Use the minimum duration across the chord cluster (clamped to remaining measure ticks)
                step_dur = min(min(c[1] for c in chord_group), measure_ticks - cursor_tick)
                if step_dur <= 0:
                    break
                pieces = _decompose_ticks(step_dur)
                for p_idx, (pticks, ptype, pdots) in enumerate(pieces):
                    dot_xml = "<dot/>" * pdots
                    is_first_piece = p_idx == 0
                    is_last_piece = p_idx == len(pieces) - 1
                    for c_idx, (_co, _cd, cmidi, c_tie_start, c_tie_stop) in enumerate(chord_group):
                        chord_tag = "<chord/>" if c_idx > 0 else ""
                        pitch_xml = _midi_to_pitch_xml(cmidi, is_percussion=is_perc)
                        need_stop = (c_tie_stop and is_first_piece) or (not is_first_piece)
                        need_start = (c_tie_start and is_last_piece) or (not is_last_piece)
                        tie_tags = ""
                        notations_inner = ""
                        if need_stop:
                            tie_tags += '<tie type="stop"/>'
                            notations_inner += '<tied type="stop"/>'
                        if need_start:
                            tie_tags += '<tie type="start"/>'
                            notations_inner += '<tied type="start"/>'
                        notations_xml = f"<notations>{notations_inner}</notations>" if notations_inner else ""
                        p_lines.append(
                            f"      <note>{chord_tag}{pitch_xml}<duration>{pticks}</duration>"
                            f"{tie_tags}<voice>1</voice><type>{ptype}</type>{dot_xml}{notations_xml}</note>"
                        )
                cursor_tick += step_dur

            if cursor_tick < measure_ticks:
                _emit_rest(measure_ticks - cursor_tick)

            if m_idx == measure_count - 1:
                p_lines.append('      <barline location="right"><bar-style>light-heavy</bar-style></barline>')
            p_lines.append("    </measure>")
        p_lines.append("  </part>")
        parts_xml.append("\n".join(p_lines))

    clean_title = _XML_CTRL_RE.sub("", (title or "Juno Pocket Orchestra")).strip() or "Juno Pocket Orchestra"
    # Standalone MusicXML 4.0 without external network DOCTYPE URI (V2-L-03)
    xml_doc = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<score-partwise version="4.0">',
            f"  <work><work-title>{_xml_text(clean_title)}</work-title></work>",
            "  <identification>",
            '    <creator type="composer">Juno Pocket Orchestra</creator>',
            "    <encoding><software>Juno v2 Offline Music Studio</software></encoding>",
            "  </identification>",
            "\n".join(part_list_lines),
            "\n".join(parts_xml),
            "</score-partwise>",
            "",
        ]
    )
    if len(xml_doc.encode("utf-8")) > MAX_XML_BYTES:
        raise ValueError(f"Generated MusicXML exceeds maximum allowed size ({MAX_XML_BYTES // (1024 * 1024)} MB).")
    return {
        "musicxml": xml_doc,
        "title": clean_title,
        "parts": all_part_names,
        "rendered_parts": [p["name"] for p in parts],
        "measure_count": measure_count,
        "bpm": resolved_bpm,
        "time_sig": resolved_ts,
        "truncated": truncated,
        "warnings": xml_warnings,
        "used_ai": False,
    }


def render_with_musescore_cli(
    musicxml: str,
    *,
    musescore_exe: str,
    output_format: str = "svg",
) -> dict[str, Any]:
    """Optional future hook: invoke a strictly validated local MuseScore executable using `%TEMP%\\juno_musescore`."""
    validated = validate_musescore_exe_path(musescore_exe)
    if not validated:
        raise ValueError("Configured MuseScore executable path is empty.")
    exe = Path(validated)
    fmt = "pdf" if output_format.lower() == "pdf" else "svg"
    tmp_root = Path(tempfile.gettempdir()) / "juno_musescore"
    tmp_root.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="score_", dir=str(tmp_root)))
    try:
        in_file = work_dir / "score.musicxml"
        out_file = work_dir / f"score.{fmt}"
        in_file.write_text(musicxml, encoding="utf-8")
        proc = subprocess.run(
            [str(exe), "-o", str(out_file), str(in_file)],
            shell=False,
            capture_output=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"MuseScore exited with code {proc.returncode}.")
        if fmt == "svg":
            svg_files = sorted(work_dir.glob("score*.svg"))
            if not svg_files:
                raise RuntimeError("MuseScore produced no SVG output.")
            return {"format": "svg", "pages": [f.read_text(encoding="utf-8", errors="replace") for f in svg_files]}
        if not out_file.is_file():
            raise RuntimeError("MuseScore produced no PDF output.")
        return {"format": "pdf", "size_bytes": out_file.stat().st_size}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


class MusicStudioService:
    """SQLite-backed Juno Piano & Pocket Orchestra store + offline `.wav` exporter."""

    def __init__(self, db: JunoDatabase, *, music_dir: str | Path = DEFAULT_MUSIC_EXPORT_DIR) -> None:
        self.db = db
        self.music_dir = Path(music_dir)
        self.music_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with self.db.transaction(immediate=True) as conn:
            _exec_sql_statements(conn, PIANO_SCHEMA_SQL)
            cols = {str(r["name"]) for r in conn.execute("PRAGMA table_info(piano_compositions);").fetchall()}
            if "rows_json" not in cols:
                conn.execute("ALTER TABLE piano_compositions ADD COLUMN rows_json TEXT NOT NULL DEFAULT '[]'")

    @staticmethod
    def _row_to_comp(row: Any) -> dict[str, Any]:
        d = dict(row)
        try:
            mixer = json.loads(d.pop("mixer_json", "{}"))
            if not isinstance(mixer, dict):
                mixer = {}
        except Exception:
            mixer = {}
        d["mixer"] = mixer
        try:
            raw_rows = json.loads(d.pop("rows_json", "[]"))
            rows = normalize_orchestra_rows(raw_rows, min_bars=1) if isinstance(raw_rows, list) and raw_rows else []
        except Exception:
            rows = []
        d["rows"] = rows
        return d

    def get_templates(self) -> list[dict[str, Any]]:
        return list(STARTER_TEMPLATES)

    def list_compositions(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM piano_compositions ORDER BY updated_at DESC, id DESC"
            ).fetchall()
            return [self._row_to_comp(r) for r in rows]

    def get_composition(self, comp_id: int) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM piano_compositions WHERE id = ?", (comp_id,)).fetchone()
            return self._row_to_comp(row) if row is not None else None

    def create_composition(
        self,
        *,
        title: str = "Untitled Piece",
        sheet_code: str = "",
        bpm: int = 96,
        time_sig: str = "4/4",
        mixer: dict[str, Any] | None = None,
        rows: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        clean_title = (title or "Untitled Piece").strip() or "Untitled Piece"
        safe_bpm = max(30, min(260, int(bpm or 96)))
        safe_ts = time_sig if time_sig in ("4/4", "3/4", "6/8") else "4/4"
        norm_rows = normalize_orchestra_rows(rows, min_bars=1) if rows else []
        now = utc_now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO piano_compositions (title, sheet_code, bpm, time_sig, mixer_json, rows_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (clean_title, sheet_code or "", safe_bpm, safe_ts, json.dumps(mixer or {}), json.dumps(norm_rows), now, now),
            )
            row = conn.execute("SELECT * FROM piano_compositions WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._row_to_comp(row)

    def update_composition(
        self,
        comp_id: int,
        *,
        title: str | None = None,
        sheet_code: str | None = None,
        bpm: int | None = None,
        time_sig: str | None = None,
        mixer: dict[str, Any] | None = None,
        rows: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        current = self.get_composition(comp_id)
        if current is None:
            return None
        next_title = (title.strip() or "Untitled Piece") if title is not None else current["title"]
        next_code = sheet_code if sheet_code is not None else current["sheet_code"]
        next_bpm = max(30, min(260, int(bpm))) if bpm is not None else int(current["bpm"])
        next_ts = time_sig if time_sig in ("4/4", "3/4", "6/8") else current["time_sig"]
        next_mix = mixer if mixer is not None else current["mixer"]
        next_rows = normalize_orchestra_rows(rows, min_bars=1) if rows is not None else current.get("rows", [])
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE piano_compositions
                SET title = ?, sheet_code = ?, bpm = ?, time_sig = ?, mixer_json = ?, rows_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (next_title, next_code, next_bpm, next_ts, json.dumps(next_mix), json.dumps(next_rows), now, comp_id),
            )
            row = conn.execute("SELECT * FROM piano_compositions WHERE id = ?", (comp_id,)).fetchone()
            return self._row_to_comp(row)

    def delete_composition(self, comp_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM piano_compositions WHERE id = ?", (comp_id,))
            return cur.rowcount > 0

    def save_wav_to_music_folder(
        self,
        *,
        title: str,
        sheet_code: str,
        bpm: int | None = None,
        time_sig: str = "4/4",
        mixer: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Render `.wav` offline and save directly into `G:\\june\\juno_v2\\music\\`."""
        wav_bytes, parsed = render_sheet_to_wav_bytes(
            sheet_code,
            bpm=bpm,
            time_sig=time_sig,
            mixer=mixer,
        )
        filename = safe_wav_filename(title)
        dest = (self.music_dir / filename).resolve()
        if self.music_dir.resolve() not in dest.parents:
            raise ValueError("Invalid target path inside music folder.")
        dest.write_bytes(wav_bytes)
        return {
            "filename": filename,
            "path": str(dest),
            "url": f"/music/{filename}",
            "size_bytes": len(wav_bytes),
            "duration_seconds": parsed["duration_seconds"],
            "note_count": parsed["note_count"],
            "used_ai": False,
        }

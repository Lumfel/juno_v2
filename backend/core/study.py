"""Juno Study & Flashcards (`study_decks`, `study_cards`, `study_reviews`) — 100% Offline SM-2 Engine.

Strictly enforces rules.md & phase.md (Phase 8):
- 100% offline, pure-algorithm SM-2 spaced repetition persisted in `G:\\june\\juno_v2\\data\\juno.db`
  (zero automatic AI calls).
- Supports standard Front/Back cards, Cloze deletions (`{{c1::answer}}` and `{{c1::answer::hint}}`),
  tags, and optional gallery artwork references from `G:\\june\\juno_v2\\gallery\\` (never SQLite blobs).
- Tracks ease factor, interval days, repetitions, due dates, daily review streaks, and retention %.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from .db import JunoDatabase, _exec_sql_statements
from .gallery import DEFAULT_GALLERY_DIR

ReviewRating = Literal["again", "hard", "good", "easy"]

RATING_TO_QUALITY: dict[str, int] = {
    "again": 1,
    "hard": 3,
    "good": 4,
    "easy": 5,
}

MAX_SM2_INTERVAL_DAYS = 36500
INTRA_SESSION_REQUEUE_MINUTES = 15

# Supports colons (`3:2`, `14:30`, URLs) inside Cloze answers while preserving `::hint` syntax
_CLOZE_RE = re.compile(r"\{\{c(\d+)::((?:(?!::|\}\}).)+)(?:::((?:(?!\}\}).)+))?\}\}", re.IGNORECASE)
_SAFE_IMG_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _utc_iso_z(dt: datetime | None = None) -> str:
    """Standardize all Study timestamps to UTC ISO-8601 with trailing `Z`."""
    val = dt or datetime.now(timezone.utc)
    return val.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_iso_utc(raw: str) -> datetime | None:
    s = (raw or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None

STUDY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS study_decks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    deck_id INTEGER NOT NULL REFERENCES study_decks(id) ON DELETE CASCADE,
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    cloze_text TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '',
    image_filename TEXT NOT NULL DEFAULT '',
    ease_factor REAL NOT NULL DEFAULT 2.5,
    interval_days INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    next_review_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id INTEGER NOT NULL REFERENCES study_cards(id) ON DELETE CASCADE,
    deck_id INTEGER NOT NULL REFERENCES study_decks(id) ON DELETE CASCADE,
    rating TEXT NOT NULL CHECK (rating IN ('again', 'hard', 'good', 'easy')),
    quality INTEGER NOT NULL,
    prev_interval INTEGER NOT NULL DEFAULT 0,
    new_interval INTEGER NOT NULL DEFAULT 0,
    prev_ease REAL NOT NULL DEFAULT 2.5,
    new_ease REAL NOT NULL DEFAULT 2.5,
    reviewed_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_study_cards_deck ON study_cards(deck_id, next_review_at);
CREATE INDEX IF NOT EXISTS idx_study_reviews_time ON study_reviews(reviewed_at DESC);
"""


def _sanitize_gallery_filename(raw: str) -> str:
    cleaned = (raw or "").strip()
    if not cleaned:
        return ""
    if "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        return ""
    name = Path(cleaned).name
    return name if _SAFE_IMG_RE.match(name) else ""


def parse_cloze(cloze_text: str, target_index: int = 1) -> dict[str, Any]:
    """Parse `{{c1::answer}}` or `{{c1::answer::hint}}` into deterministic prompt & revealed answer."""
    src = (cloze_text or "").strip()
    if not src:
        return {"has_cloze": False, "prompt": "", "answer": "", "targets": [], "indices": []}

    matches = list(_CLOZE_RE.finditer(src))
    if not matches:
        return {"has_cloze": False, "prompt": src, "answer": src, "targets": [], "indices": []}

    indices = sorted({int(m.group(1)) for m in matches})
    active_idx = target_index if target_index in indices else indices[0]
    targets: list[str] = []

    def _mask(m: re.Match[str]) -> str:
        idx = int(m.group(1))
        ans = m.group(2).strip()
        hint = (m.group(3) or "").strip()
        if idx == active_idx:
            targets.append(ans)
            return f"[{hint}]" if hint else "[…]"
        return ans

    def _reveal(m: re.Match[str]) -> str:
        return m.group(2).strip()

    prompt = _CLOZE_RE.sub(_mask, src)
    answer = _CLOZE_RE.sub(_reveal, src)
    return {
        "has_cloze": True,
        "prompt": prompt,
        "answer": answer,
        "targets": targets,
        "indices": indices,
    }


def compute_sm2(
    *,
    rating: ReviewRating,
    ease_factor: float = 2.5,
    interval_days: int = 0,
    repetitions: int = 0,
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    """Pure-algorithm SM-2 spaced repetition calculation (0 AI)."""
    if rating not in RATING_TO_QUALITY:
        raise ValueError(f"Unsupported rating '{rating}'. Expected one of {tuple(RATING_TO_QUALITY)}.")

    q = RATING_TO_QUALITY[rating]
    ef = max(1.3, float(ease_factor or 2.5))
    prev_int = max(0, int(interval_days or 0))
    reps = max(0, int(repetitions or 0))
    now = now_dt or datetime.now(timezone.utc)

    if q < 3:
        new_reps = 0
        new_interval = 0
        new_ef = round(max(1.3, ef - 0.2), 3)
        # Re-study inside the current session (10 minutes)
        next_dt = now + timedelta(minutes=10)
    else:
        new_reps = reps + 1
        if new_reps == 1:
            new_interval = 4 if rating == "easy" else 1
        elif new_reps == 2:
            new_interval = 8 if rating == "easy" else (3 if rating == "hard" else 6)
        else:
            mult = 1.3 if rating == "easy" else (0.8 if rating == "hard" else 1.0)
            new_interval = max(1, int(round(max(1, prev_int) * ef * mult)))
        new_interval = min(MAX_SM2_INTERVAL_DAYS, new_interval)
        delta_ef = 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)
        new_ef = round(max(1.3, ef + delta_ef), 3)
        next_dt = now + timedelta(days=new_interval)

    return {
        "rating": rating,
        "quality": q,
        "ease_factor": new_ef,
        "interval_days": new_interval,
        "repetitions": new_reps,
        "next_review_at": _utc_iso_z(next_dt),
    }


def _enrich_card(row: Any, now_iso: str) -> dict[str, Any]:
    d = dict(row)
    img = str(d.get("image_filename") or "")
    d["image_url"] = f"/gallery/{img}" if img else ""
    now_dt = _parse_iso_utc(now_iso) or datetime.now(timezone.utc)
    next_dt = _parse_iso_utc(str(d.get("next_review_at") or ""))
    is_exact_due = True if next_dt is None else (next_dt <= now_dt)
    is_learning_due = (
        int(d.get("interval_days") or 0) == 0
        and int(d.get("repetitions") or 0) == 0
        and next_dt is not None
        and next_dt <= (now_dt + timedelta(minutes=INTRA_SESSION_REQUEUE_MINUTES))
    )
    d["is_due"] = is_exact_due or is_learning_due
    d["is_learning_due"] = is_learning_due

    cloze_raw = str(d.get("cloze_text") or "")
    base_cloze = parse_cloze(cloze_raw)
    if base_cloze["has_cloze"] and len(base_cloze["indices"]) > 1:
        reps = max(0, int(d.get("repetitions") or 0))
        target_idx = base_cloze["indices"][reps % len(base_cloze["indices"])]
        cloze_parsed = parse_cloze(cloze_raw, target_index=target_idx)
    else:
        cloze_parsed = base_cloze
    d["cloze_parsed"] = cloze_parsed
    # Live interval previews for Again / Hard / Good / Easy buttons
    d["interval_previews"] = {
        r: compute_sm2(
            rating=r,  # type: ignore[arg-type]
            ease_factor=float(d["ease_factor"]),
            interval_days=int(d["interval_days"]),
            repetitions=int(d["repetitions"]),
        )["interval_days"]
        for r in ("again", "hard", "good", "easy")
    }
    return d


class StudyService:
    """SQLite-backed SM-2 spaced repetition deck, card, review & analytics engine."""

    def __init__(self, db: JunoDatabase, *, gallery_dir: str | Path = DEFAULT_GALLERY_DIR) -> None:
        self.db = db
        self.gallery_dir = Path(gallery_dir)
        self._init_schema()

    def _init_schema(self) -> None:
        with self.db.transaction(immediate=True) as conn:
            _exec_sql_statements(conn, STUDY_SCHEMA_SQL)

    # ------------------------------------------------------------------
    # Decks CRUD
    # ------------------------------------------------------------------
    def list_decks(self) -> list[dict[str, Any]]:
        now = _utc_iso_z()
        requeue_cutoff = _utc_iso_z(datetime.now(timezone.utc) + timedelta(minutes=INTRA_SESSION_REQUEUE_MINUTES))
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT d.*,
                       COUNT(c.id) AS card_count,
                       SUM(
                           CASE
                               WHEN c.id IS NOT NULL
                                AND (
                                    c.next_review_at <= ?
                                    OR (c.interval_days = 0 AND c.repetitions = 0 AND c.next_review_at <= ?)
                                )
                               THEN 1 ELSE 0
                           END
                       ) AS due_count,
                       SUM(CASE WHEN c.id IS NOT NULL AND c.repetitions >= 3 THEN 1 ELSE 0 END) AS mastered_count
                FROM study_decks d
                LEFT JOIN study_cards c ON c.deck_id = d.id
                GROUP BY d.id
                ORDER BY d.updated_at DESC, d.id DESC
                """,
                (now, requeue_cutoff),
            ).fetchall()
            out = []
            for r in rows:
                item = dict(r)
                item["card_count"] = int(item["card_count"] or 0)
                item["due_count"] = int(item["due_count"] or 0)
                item["mastered_count"] = int(item["mastered_count"] or 0)
                out.append(item)
            return out

    def get_deck(self, deck_id: int) -> dict[str, Any] | None:
        now = _utc_iso_z()
        requeue_cutoff = _utc_iso_z(datetime.now(timezone.utc) + timedelta(minutes=INTRA_SESSION_REQUEUE_MINUTES))
        with self.db.transaction() as conn:
            row = conn.execute(
                """
                SELECT d.*,
                       COUNT(c.id) AS card_count,
                       SUM(
                           CASE
                               WHEN c.id IS NOT NULL
                                AND (
                                    c.next_review_at <= ?
                                    OR (c.interval_days = 0 AND c.repetitions = 0 AND c.next_review_at <= ?)
                                )
                               THEN 1 ELSE 0
                           END
                       ) AS due_count,
                       SUM(CASE WHEN c.id IS NOT NULL AND c.repetitions >= 3 THEN 1 ELSE 0 END) AS mastered_count
                FROM study_decks d
                LEFT JOIN study_cards c ON c.deck_id = d.id
                WHERE d.id = ?
                GROUP BY d.id
                """,
                (now, requeue_cutoff, deck_id),
            ).fetchone()
            if row is None:
                return None
            item = dict(row)
            item["card_count"] = int(item["card_count"] or 0)
            item["due_count"] = int(item["due_count"] or 0)
            item["mastered_count"] = int(item["mastered_count"] or 0)
            return item

    def create_deck(self, name: str, description: str = "") -> dict[str, Any]:
        clean = (name or "").strip()
        if not clean:
            raise ValueError("Deck name cannot be empty.")
        now = _utc_iso_z()
        with self.db.transaction() as conn:
            existing = conn.execute("SELECT id FROM study_decks WHERE lower(name) = lower(?)", (clean,)).fetchone()
            if existing is not None:
                raise ValueError(f"A deck named '{clean}' already exists.")
            cur = conn.execute(
                "INSERT INTO study_decks (name, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (clean, (description or "").strip(), now, now),
            )
            deck_id = int(cur.lastrowid)
        deck = self.get_deck(deck_id)
        assert deck is not None
        return deck

    def update_deck(self, deck_id: int, *, name: str | None = None, description: str | None = None) -> dict[str, Any] | None:
        current = self.get_deck(deck_id)
        if current is None:
            return None
        next_name = (name.strip() or current["name"]) if name is not None else current["name"]
        next_desc = description.strip() if description is not None else current["description"]
        now = _utc_iso_z()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE study_decks SET name = ?, description = ?, updated_at = ? WHERE id = ?",
                (next_name, next_desc, now, deck_id),
            )
        return self.get_deck(deck_id)

    def delete_deck(self, deck_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM study_decks WHERE id = ?", (deck_id,))
            return cur.rowcount > 0

    def ensure_starter_deck(self) -> dict[str, Any]:
        """Return existing decks or create a helpful starter deck if empty."""
        decks = self.list_decks()
        if decks:
            return decks[0]
        deck = self.create_deck(
            "Juno Starter Deck",
            "Sample cards demonstrating Front/Back, Cloze deletions, and multilingual vocabulary.",
        )
        self.create_card(
            deck_id=deck["id"],
            front="What algorithm powers Juno Study's offline spaced repetition?",
            back="SM-2 (SuperMemo 2) — computes optimal intervals and ease factors 100% locally with zero AI.",
            tags="juno, sm-2",
        )
        self.create_card(
            deck_id=deck["id"],
            front="Cloze Example",
            back="Double-entry accounting enforces that debits equal credits.",
            cloze_text="In double-entry accounting, {{c1::Assets::equation}} = Liabilities + {{c1::Equity}}.",
            tags="accounting, cloze",
        )
        self.create_card(
            deck_id=deck["id"],
            front="kasingkasing (HIL) → Tagalog / Spanish / English",
            back="Tagalog: puso · Spanish: corazón · English: heart",
            tags="hil, tl, es, vocab",
        )
        refreshed = self.get_deck(deck["id"])
        assert refreshed is not None
        return refreshed

    # ------------------------------------------------------------------
    # Cards CRUD & Quick-Add
    # ------------------------------------------------------------------
    def list_cards(
        self,
        *,
        deck_id: int | None = None,
        due_only: bool = False,
        tag: str = "",
        q: str = "",
    ) -> list[dict[str, Any]]:
        now_dt = datetime.now(timezone.utc)
        now = _utc_iso_z(now_dt)
        requeue_cutoff = _utc_iso_z(now_dt + timedelta(minutes=INTRA_SESSION_REQUEUE_MINUTES))
        clauses: list[str] = []
        params: list[Any] = []
        if deck_id is not None:
            clauses.append("deck_id = ?")
            params.append(deck_id)
        if due_only:
            clauses.append("(next_review_at <= ? OR (interval_days = 0 AND repetitions = 0 AND next_review_at <= ?))")
            params.extend([now, requeue_cutoff])
        if tag.strip():
            clauses.append("lower(tags) LIKE ?")
            params.append(f"%{tag.strip().lower()}%")
        if q.strip():
            like = f"%{q.strip().lower()}%"
            clauses.append("(lower(front) LIKE ? OR lower(back) LIKE ? OR lower(cloze_text) LIKE ? OR lower(tags) LIKE ?)")
            params.extend([like, like, like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM study_cards {where} ORDER BY next_review_at ASC, id DESC",
                params,
            ).fetchall()
            return [_enrich_card(r, now) for r in rows]

    def get_card(self, card_id: int) -> dict[str, Any] | None:
        now = _utc_iso_z()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM study_cards WHERE id = ?", (card_id,)).fetchone()
            return _enrich_card(row, now) if row is not None else None

    def create_card(
        self,
        *,
        deck_id: int,
        front: str = "",
        back: str = "",
        cloze_text: str = "",
        tags: str = "",
        image_filename: str = "",
    ) -> dict[str, Any]:
        c_cloze = (cloze_text or "").strip()
        c_front = (front or "").strip()
        c_back = (back or "").strip()
        if c_cloze:
            parsed = parse_cloze(c_cloze)
            if not c_front:
                c_front = parsed["prompt"]
            if not c_back:
                c_back = parsed["answer"]
        if not c_front or not c_back:
            raise ValueError("Provide either Front & Back text or a Cloze text with {{c1::...}}.")

        safe_img = _sanitize_gallery_filename(image_filename)
        now = _utc_iso_z()
        with self.db.transaction() as conn:
            deck = conn.execute("SELECT id FROM study_decks WHERE id = ?", (deck_id,)).fetchone()
            if deck is None:
                raise LookupError(f"Study deck #{deck_id} not found.")
            cur = conn.execute(
                """
                INSERT INTO study_cards (
                    deck_id, front, back, cloze_text, tags, image_filename,
                    ease_factor, interval_days, repetitions, next_review_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 2.5, 0, 0, ?, ?, ?)
                """,
                (deck_id, c_front, c_back, c_cloze, (tags or "").strip(), safe_img, now, now, now),
            )
            conn.execute("UPDATE study_decks SET updated_at = ? WHERE id = ?", (now, deck_id))
            row = conn.execute("SELECT * FROM study_cards WHERE id = ?", (cur.lastrowid,)).fetchone()
            return _enrich_card(row, now)

    def update_card(
        self,
        card_id: int,
        *,
        front: str | None = None,
        back: str | None = None,
        cloze_text: str | None = None,
        tags: str | None = None,
        image_filename: str | None = None,
        deck_id: int | None = None,
    ) -> dict[str, Any] | None:
        current = self.get_card(card_id)
        if current is None:
            return None
        next_cloze = cloze_text.strip() if cloze_text is not None else str(current["cloze_text"])
        next_front = front.strip() if front is not None else str(current["front"])
        next_back = back.strip() if back is not None else str(current["back"])
        if next_cloze and (front is None or not next_front):
            next_front = parse_cloze(next_cloze)["prompt"]
        if next_cloze and (back is None or not next_back):
            next_back = parse_cloze(next_cloze)["answer"]
        next_tags = tags.strip() if tags is not None else str(current["tags"])
        next_img = _sanitize_gallery_filename(image_filename) if image_filename is not None else str(current["image_filename"])
        next_deck = int(deck_id) if deck_id is not None else int(current["deck_id"])
        now = _utc_iso_z()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE study_cards
                SET deck_id = ?, front = ?, back = ?, cloze_text = ?, tags = ?, image_filename = ?, updated_at = ?
                WHERE id = ?
                """,
                (next_deck, next_front, next_back, next_cloze, next_tags, next_img, now, card_id),
            )
            row = conn.execute("SELECT * FROM study_cards WHERE id = ?", (card_id,)).fetchone()
            return _enrich_card(row, now)

    def delete_card(self, card_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM study_cards WHERE id = ?", (card_id,))
            return cur.rowcount > 0

    def quick_add_card(
        self,
        *,
        front: str,
        back: str,
        cloze_text: str = "",
        tags: str = "",
        deck_name: str = "Word & Dictionary",
    ) -> dict[str, Any]:
        dname = (deck_name or "Word & Dictionary").strip() or "Word & Dictionary"
        now = _utc_iso_z()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT id FROM study_decks WHERE lower(name) = lower(?)", (dname,)).fetchone()
            if row is None:
                cur = conn.execute(
                    "INSERT INTO study_decks (name, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (dname, "Cards sent from Juno Word, Dictionary, and Translator.", now, now),
                )
                deck_id = int(cur.lastrowid)
            else:
                deck_id = int(row["id"])
        card = self.create_card(deck_id=deck_id, front=front, back=back, cloze_text=cloze_text, tags=tags)
        return {"card": card, "deck_name": dname}

    # ------------------------------------------------------------------
    # SM-2 Review Submission & Analytics (Streaks + Retention %)
    # ------------------------------------------------------------------
    def review_card(self, card_id: int, rating: ReviewRating) -> dict[str, Any]:
        current = self.get_card(card_id)
        if current is None:
            raise LookupError(f"Study card #{card_id} not found.")

        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        sm2 = compute_sm2(
            rating=rating,
            ease_factor=float(current["ease_factor"]),
            interval_days=int(current["interval_days"]),
            repetitions=int(current["repetitions"]),
            now_dt=now_dt,
        )

        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE study_cards
                SET ease_factor = ?, interval_days = ?, repetitions = ?, next_review_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    sm2["ease_factor"],
                    sm2["interval_days"],
                    sm2["repetitions"],
                    sm2["next_review_at"],
                    now_iso,
                    card_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO study_reviews (
                    card_id, deck_id, rating, quality, prev_interval, new_interval, prev_ease, new_ease, reviewed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card_id,
                    int(current["deck_id"]),
                    rating,
                    sm2["quality"],
                    int(current["interval_days"]),
                    sm2["interval_days"],
                    float(current["ease_factor"]),
                    sm2["ease_factor"],
                    now_iso,
                ),
            )
            row = conn.execute("SELECT * FROM study_cards WHERE id = ?", (card_id,)).fetchone()

        return {
            "card": _enrich_card(row, now_iso),
            "sm2": sm2,
            "used_ai": False,
        }

    def get_stats(self, *, now_local: datetime | None = None) -> dict[str, Any]:
        if now_local is None:
            local_now = datetime.now().astimezone()
        elif now_local.tzinfo is None:
            local_now = now_local.astimezone()
        else:
            local_now = now_local
        local_tz = local_now.tzinfo
        utc_now = local_now.astimezone(timezone.utc)
        now_iso = _utc_iso_z(utc_now)
        requeue_cutoff = _utc_iso_z(utc_now + timedelta(minutes=INTRA_SESSION_REQUEUE_MINUTES))
        today_local = local_now.date()
        today_str = today_local.isoformat()

        with self.db.transaction() as conn:
            total_decks = int(conn.execute("SELECT COUNT(*) FROM study_decks").fetchone()[0])
            total_cards = int(conn.execute("SELECT COUNT(*) FROM study_cards").fetchone()[0])
            due_today = int(
                conn.execute(
                    """
                    SELECT COUNT(*) FROM study_cards
                    WHERE next_review_at <= ?
                       OR (interval_days = 0 AND repetitions = 0 AND next_review_at <= ?)
                    """,
                    (now_iso, requeue_cutoff),
                ).fetchone()[0]
            )
            mastered_cards = int(
                conn.execute("SELECT COUNT(*) FROM study_cards WHERE repetitions >= 3").fetchone()[0]
            )
            rev_rows = conn.execute(
                "SELECT reviewed_at, quality FROM study_reviews ORDER BY reviewed_at DESC"
            ).fetchall()

        total_reviews = len(rev_rows)
        passed_reviews = sum(1 for r in rev_rows if int(r["quality"]) >= 3)
        retention_pct = round((passed_reviews / total_reviews) * 100.0, 1) if total_reviews else 100.0

        # Map every review timestamp to the user's local machine calendar date
        day_counts: dict[str, dict[str, int]] = {}
        active_days: set[str] = set()
        for r in rev_rows:
            ts = str(r["reviewed_at"] or "")
            parsed_utc = _parse_iso_utc(ts)
            d = parsed_utc.astimezone(local_tz).date().isoformat() if parsed_utc is not None else ts[:10]
            active_days.add(d)
            slot = day_counts.setdefault(d, {"count": 0, "passed": 0})
            slot["count"] += 1
            if int(r["quality"]) >= 3:
                slot["passed"] += 1

        reviewed_today = day_counts.get(today_str, {}).get("count", 0)

        # Compute consecutive-day streak in local time ending today (or yesterday if not reviewed yet today)
        streak_days = 0
        cursor_day = today_local
        if cursor_day.isoformat() not in active_days:
            cursor_day = cursor_day - timedelta(days=1)
        while cursor_day.isoformat() in active_days:
            streak_days += 1
            cursor_day = cursor_day - timedelta(days=1)

        history_7d = []
        for offset in range(6, -1, -1):
            day_str = (today_local - timedelta(days=offset)).isoformat()
            slot = day_counts.get(day_str, {"count": 0, "passed": 0})
            history_7d.append({"date": day_str, "count": slot["count"], "passed": slot["passed"]})

        return {
            "total_decks": total_decks,
            "total_cards": total_cards,
            "due_today": due_today,
            "mastered_cards": mastered_cards,
            "total_reviews": total_reviews,
            "reviewed_today": reviewed_today,
            "retention_pct": retention_pct,
            "streak_days": streak_days,
            "history_7d": history_7d,
            "used_ai": False,
        }

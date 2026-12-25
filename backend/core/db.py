"""SQLite WAL + FTS5 persistence layer for Juno v2 (`data/juno.db`).

Follows rules.md:
- Always enables WAL mode, synchronous=NORMAL, and 64 MB mmap_size.
- Uses SQLite FTS5 for chat history, memory notes, and the offline EN/TL/HIL lexicon.
- 100% offline, zero external services, standard-library sqlite3 only.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = ROOT_DIR / "data" / "juno.db"

DEFAULT_SETTINGS: dict[str, Any] = {
    "name": "Juno",
    "model": "qwen3:4b",
    "theme": "paul",
    "think_off": True,
    "grain": True,
    "ambient": True,
    "particles_3d_enabled": True,
    "bg_3d_mode": "juno_3d",
    "bg_3d_shape": "emblem",
    "bg_3d_scale": 1.0,
    "bg_3d_spread": 1.0,
    "bg_3d_opacity": 0.65,
    "bg_3d_force_mode": "repel",
    "bg_3d_force_radius": 115,
    "bg_3d_auto_morph": False,
    "jelly": True,
    "currency": "PHP",
    "about_user": "",
    "poem_loop": True,
    "music_on": False,
    "music_shuffle": False,
    "music_volume": 0.35,
    "close_to_tray": False,
    "musescore_exe_path": "",
    "tts_rate": 1.0,
    "tts_voice": "",
    "cross_app_dictation_enabled": False,
    "cross_app_dictation_hotkey": "ctrl+alt+space",
}

VALID_THEMES = (
    "paul",
    "warm",
    "golden",
    "far",
    "cool",
    "sill",
    "paris",
    "mirage",
    "lantern",
    "cherry",
)


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


SCHEMA_V1_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workspaces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color TEXT NOT NULL DEFAULT '#0b72a8',
    is_default INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL DEFAULT 'default',
    mode TEXT NOT NULL DEFAULT 'friend',
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system', 'tool')),
    content TEXT NOT NULL,
    model TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS chats_fts USING fts5(
    content,
    session_id UNINDEXED,
    mode UNINDEXED,
    content='chats',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS chats_ai AFTER INSERT ON chats BEGIN
    INSERT INTO chats_fts(rowid, content, session_id, mode)
    VALUES (new.id, new.content, new.session_id, new.mode);
END;

CREATE TRIGGER IF NOT EXISTS chats_ad AFTER DELETE ON chats BEGIN
    INSERT INTO chats_fts(chats_fts, rowid, content, session_id, mode)
    VALUES ('delete', old.id, old.content, old.session_id, old.mode);
END;

CREATE TRIGGER IF NOT EXISTS chats_au AFTER UPDATE ON chats BEGIN
    INSERT INTO chats_fts(chats_fts, rowid, content, session_id, mode)
    VALUES ('delete', old.id, old.content, old.session_id, old.mode);
    INSERT INTO chats_fts(rowid, content, session_id, mode)
    VALUES (new.id, new.content, new.session_id, new.mode);
END;

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    start_date TEXT NOT NULL,
    days INTEGER NOT NULL DEFAULT 1 CHECK (days >= 1),
    done INTEGER NOT NULL DEFAULT 0,
    priority TEXT NOT NULL DEFAULT 'normal',
    color TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    due_at TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    notified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workflow_nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'task',
    x REAL NOT NULL DEFAULT 120.0,
    y REAL NOT NULL DEFAULT 120.0,
    notes TEXT NOT NULL DEFAULT '',
    color TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workflow_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    source_id INTEGER NOT NULL REFERENCES workflow_nodes(id) ON DELETE CASCADE,
    target_id INTEGER NOT NULL REFERENCES workflow_nodes(id) ON DELETE CASCADE,
    label TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    entry_date TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('income', 'expense', 'transfer')),
    category TEXT NOT NULL DEFAULT 'General',
    account TEXT NOT NULL DEFAULT 'Cash',
    counter_account TEXT NOT NULL DEFAULT 'Equity',
    description TEXT NOT NULL DEFAULT '',
    amount_cents INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'PHP',
    reverses_id INTEGER REFERENCES ledger_entries(id),
    reversed_by_id INTEGER REFERENCES ledger_entries(id),
    voided INTEGER NOT NULL DEFAULT 0,
    template_key TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memory_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS memory_notes_fts USING fts5(
    title,
    content,
    tags,
    content='memory_notes',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS memory_notes_ai AFTER INSERT ON memory_notes BEGIN
    INSERT INTO memory_notes_fts(rowid, title, content, tags)
    VALUES (new.id, new.title, new.content, new.tags);
END;

CREATE TRIGGER IF NOT EXISTS memory_notes_ad AFTER DELETE ON memory_notes BEGIN
    INSERT INTO memory_notes_fts(memory_notes_fts, rowid, title, content, tags)
    VALUES ('delete', old.id, old.title, old.content, old.tags);
END;

CREATE TRIGGER IF NOT EXISTS memory_notes_au AFTER UPDATE ON memory_notes BEGIN
    INSERT INTO memory_notes_fts(memory_notes_fts, rowid, title, content, tags)
    VALUES ('delete', old.id, old.title, old.content, old.tags);
    INSERT INTO memory_notes_fts(rowid, title, content, tags)
    VALUES (new.id, new.title, new.content, new.tags);
END;

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS undo_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    summary TEXT NOT NULL,
    before_json TEXT,
    after_json TEXT,
    undone INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lexicon (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    en TEXT NOT NULL,
    tl TEXT NOT NULL,
    hil TEXT NOT NULL,
    pos TEXT NOT NULL DEFAULT 'noun',
    notes TEXT NOT NULL DEFAULT '',
    user_added INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(en, tl, hil, pos)
);

CREATE VIRTUAL TABLE IF NOT EXISTS lexicon_fts USING fts5(
    en,
    tl,
    hil,
    pos UNINDEXED,
    content='lexicon',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS lexicon_ai AFTER INSERT ON lexicon BEGIN
    INSERT INTO lexicon_fts(rowid, en, tl, hil, pos)
    VALUES (new.id, new.en, new.tl, new.hil, new.pos);
END;

CREATE TRIGGER IF NOT EXISTS lexicon_ad AFTER DELETE ON lexicon BEGIN
    INSERT INTO lexicon_fts(lexicon_fts, rowid, en, tl, hil, pos)
    VALUES ('delete', old.id, old.en, old.tl, old.hil, old.pos);
END;

CREATE TRIGGER IF NOT EXISTS lexicon_au AFTER UPDATE ON lexicon BEGIN
    INSERT INTO lexicon_fts(lexicon_fts, rowid, en, tl, hil, pos)
    VALUES ('delete', old.id, old.en, old.tl, old.hil, old.pos);
    INSERT INTO lexicon_fts(rowid, en, tl, hil, pos)
    VALUES (new.id, new.en, new.tl, new.hil, new.pos);
END;

CREATE INDEX IF NOT EXISTS idx_chats_session ON chats(session_id, id);
CREATE INDEX IF NOT EXISTS idx_tasks_workspace ON tasks(workspace_id, done, start_date);
CREATE INDEX IF NOT EXISTS idx_reminders_workspace ON reminders(workspace_id, done, due_at);
CREATE INDEX IF NOT EXISTS idx_ledger_workspace ON ledger_entries(workspace_id, entry_date, id);
CREATE INDEX IF NOT EXISTS idx_undo_active ON undo_log(undone, id);
CREATE INDEX IF NOT EXISTS idx_lexicon_en ON lexicon(en COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_lexicon_tl ON lexicon(tl COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_lexicon_hil ON lexicon(hil COLLATE NOCASE);
"""


SCHEMA_V2_PERSONAL_DICT_SQL = """
CREATE TABLE IF NOT EXISTS personal_dictionary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT NOT NULL UNIQUE COLLATE NOCASE,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_personal_dict_word ON personal_dictionary(word COLLATE NOCASE);
"""

SCHEMA_V3_LEDGER_SQL = """
CREATE TABLE IF NOT EXISTS ledger_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    code TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    account_type TEXT NOT NULL CHECK (account_type IN ('asset', 'liability', 'equity', 'income', 'expense')),
    subtype TEXT NOT NULL DEFAULT 'general',
    currency TEXT NOT NULL DEFAULT 'PHP',
    opening_balance_cents INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(workspace_id, name)
);

CREATE TABLE IF NOT EXISTS ledger_splits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id INTEGER NOT NULL REFERENCES ledger_entries(id) ON DELETE CASCADE,
    account_name TEXT NOT NULL,
    account_type TEXT NOT NULL DEFAULT 'asset',
    category TEXT NOT NULL DEFAULT 'General',
    memo TEXT NOT NULL DEFAULT '',
    signed_cents INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger_budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    month_ym TEXT NOT NULL,
    category TEXT NOT NULL,
    budget_cents INTEGER NOT NULL CHECK (budget_cents >= 0),
    rollover INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(workspace_id, month_ym, category)
);

CREATE TABLE IF NOT EXISTS ledger_reconciliations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1 REFERENCES workspaces(id) ON DELETE CASCADE,
    account_name TEXT NOT NULL,
    statement_date TEXT NOT NULL,
    statement_balance_cents INTEGER NOT NULL,
    reconciled_balance_cents INTEGER NOT NULL,
    entry_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'locked',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ledger_accounts_ws ON ledger_accounts(workspace_id, account_type, archived);
CREATE INDEX IF NOT EXISTS idx_ledger_splits_entry ON ledger_splits(entry_id);
CREATE INDEX IF NOT EXISTS idx_ledger_splits_acct ON ledger_splits(account_name);
CREATE INDEX IF NOT EXISTS idx_ledger_budgets_ws_month ON ledger_budgets(workspace_id, month_ym);
CREATE INDEX IF NOT EXISTS idx_ledger_reconciliations_ws ON ledger_reconciliations(workspace_id, account_name, statement_date);
"""

LEXICON_LANG_COLUMNS = ("en", "tl", "hil", "fr", "es", "ja", "ja_romaji")


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def _sanitize_fts_query(query: str) -> str:
    """Turn freeform text into a safe FTS5 prefix/term query."""
    cleaned = "".join(ch if (ch.isalnum() or ch in (" ", "'", "-")) else " " for ch in query)
    tokens = [tok.strip("'-") for tok in cleaned.split() if tok.strip("'-")]
    if not tokens:
        return ""
    return " AND ".join(f'"{tok}"*' for tok in tokens)


def _exec_sql_statements(conn: sqlite3.Connection, sql: str) -> None:
    """Execute multi-statement DDL cleanly inside an active transaction without `executescript()`."""
    buf: list[str] = []
    for raw_line in sql.splitlines():
        stripped = raw_line.strip()
        if not buf and (not stripped or stripped.startswith("--")):
            continue
        buf.append(raw_line)
        candidate = "\n".join(buf).strip()
        if candidate.endswith(";") and sqlite3.complete_statement(candidate):
            conn.execute(candidate)
            buf.clear()
    remainder = "\n".join(buf).strip()
    if remainder:
        conn.execute(remainder)


class JunoDatabase:
    """Offline SQLite WAL + FTS5 database manager for Juno v2."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_wal()
        self.migrate()

    def _ensure_wal(self) -> None:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        try:
            conn.execute("PRAGMA busy_timeout=10000;")
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA mmap_size=67108864;")
            conn.execute("PRAGMA foreign_keys=ON;")
        finally:
            conn.close()

    def connect(self, *, isolation_level: str | None = "") -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, isolation_level=isolation_level)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA mmap_size=67108864;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=10000;")
        return conn

    def checkpoint_and_release(self) -> dict[str, Any]:
        """Flush WAL frames (`PRAGMA wal_checkpoint(TRUNCATE)`) and close handles for safe drive eject."""
        conn = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
        try:
            conn.execute("PRAGMA busy_timeout=5000;")
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE);").fetchone()
            conn.execute("PRAGMA optimize;")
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
    def transaction(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = self.connect(isolation_level=None if immediate else "")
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

    def migrate(self) -> None:
        """Apply idempotent schema migrations atomically and seed default workspace & settings."""
        with self.transaction(immediate=True) as conn:
            _exec_sql_statements(conn, SCHEMA_V1_SQL)
            now = utc_now_iso()
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (1, ?)",
                (now,),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO workspaces (id, name, color, is_default, created_at)
                VALUES (1, 'Personal', '#0b72a8', 1, ?)
                """,
                (now,),
            )
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    (key, json.dumps(value), now),
                )

            # Migration V2: 6-language lexicon columns (fr, es, ja, ja_romaji, gender) + personal_dictionary
            _exec_sql_statements(conn, SCHEMA_V2_PERSONAL_DICT_SQL)
            existing_cols = {
                str(r["name"]) for r in conn.execute("PRAGMA table_info(lexicon);").fetchall()
            }
            v2_columns = (
                ("fr", "TEXT NOT NULL DEFAULT ''"),
                ("es", "TEXT NOT NULL DEFAULT ''"),
                ("ja", "TEXT NOT NULL DEFAULT ''"),
                ("ja_romaji", "TEXT NOT NULL DEFAULT ''"),
                ("gender", "TEXT NOT NULL DEFAULT ''"),
            )
            added_lex_cols = False
            for col_name, col_def in v2_columns:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE lexicon ADD COLUMN {col_name} {col_def};")
                    added_lex_cols = True

            v2_applied = conn.execute(
                "SELECT 1 FROM schema_migrations WHERE version = 2"
            ).fetchone()
            if added_lex_cols or v2_applied is None:
                _exec_sql_statements(
                    conn,
                    """
                    DROP TRIGGER IF EXISTS lexicon_ai;
                    DROP TRIGGER IF EXISTS lexicon_ad;
                    DROP TRIGGER IF EXISTS lexicon_au;
                    DROP TABLE IF EXISTS lexicon_fts;

                    CREATE VIRTUAL TABLE lexicon_fts USING fts5(
                        en,
                        tl,
                        hil,
                        fr,
                        es,
                        ja,
                        ja_romaji,
                        pos UNINDEXED,
                        content='lexicon',
                        content_rowid='id'
                    );

                    CREATE TRIGGER lexicon_ai AFTER INSERT ON lexicon BEGIN
                        INSERT INTO lexicon_fts(rowid, en, tl, hil, fr, es, ja, ja_romaji, pos)
                        VALUES (new.id, new.en, new.tl, new.hil, new.fr, new.es, new.ja, new.ja_romaji, new.pos);
                    END;

                    CREATE TRIGGER lexicon_ad AFTER DELETE ON lexicon BEGIN
                        INSERT INTO lexicon_fts(lexicon_fts, rowid, en, tl, hil, fr, es, ja, ja_romaji, pos)
                        VALUES ('delete', old.id, old.en, old.tl, old.hil, old.fr, old.es, old.ja, old.ja_romaji, old.pos);
                    END;

                    CREATE TRIGGER lexicon_au AFTER UPDATE ON lexicon BEGIN
                        INSERT INTO lexicon_fts(lexicon_fts, rowid, en, tl, hil, fr, es, ja, ja_romaji, pos)
                        VALUES ('delete', old.id, old.en, old.tl, old.hil, old.fr, old.es, old.ja, old.ja_romaji, old.pos);
                        INSERT INTO lexicon_fts(rowid, en, tl, hil, fr, es, ja, ja_romaji, pos)
                        VALUES (new.id, new.en, new.tl, new.hil, new.fr, new.es, new.ja, new.ja_romaji, new.pos);
                    END;

                    INSERT INTO lexicon_fts(lexicon_fts) VALUES('rebuild');
                    CREATE INDEX IF NOT EXISTS idx_lexicon_fr ON lexicon(fr COLLATE NOCASE);
                    CREATE INDEX IF NOT EXISTS idx_lexicon_es ON lexicon(es COLLATE NOCASE);
                    CREATE INDEX IF NOT EXISTS idx_lexicon_ja ON lexicon(ja);
                    CREATE INDEX IF NOT EXISTS idx_lexicon_ja_romaji ON lexicon(ja_romaji COLLATE NOCASE);
                    """,
                )
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (2, ?)",
                    (now,),
                )

            # Migration V3: Phase 8 Double-Entry Chart of Accounts, Splits, Budgets, Reconciliation & FTS5
            _exec_sql_statements(conn, SCHEMA_V3_LEDGER_SQL)
            ledger_cols = {
                str(r["name"]) for r in conn.execute("PRAGMA table_info(ledger_entries);").fetchall()
            }
            v3_ledger_cols = (
                ("payee", "TEXT NOT NULL DEFAULT ''"),
                ("tags", "TEXT NOT NULL DEFAULT ''"),
                ("reconcile_status", "TEXT NOT NULL DEFAULT 'uncleared'"),
                ("reconciled_at", "TEXT NOT NULL DEFAULT ''"),
                ("receipt_filename", "TEXT NOT NULL DEFAULT ''"),
                ("import_hash", "TEXT NOT NULL DEFAULT ''"),
                ("is_split", "INTEGER NOT NULL DEFAULT 0"),
            )
            added_ledger_cols = False
            for col_name, col_def in v3_ledger_cols:
                if col_name not in ledger_cols:
                    conn.execute(f"ALTER TABLE ledger_entries ADD COLUMN {col_name} {col_def};")
                    added_ledger_cols = True

            v3_applied = conn.execute(
                "SELECT 1 FROM schema_migrations WHERE version = 3"
            ).fetchone()
            if added_ledger_cols or v3_applied is None:
                _exec_sql_statements(
                    conn,
                    """
                    DROP TRIGGER IF EXISTS ledger_entries_ai;
                    DROP TRIGGER IF EXISTS ledger_entries_ad;
                    DROP TRIGGER IF EXISTS ledger_entries_au;
                    DROP TABLE IF EXISTS ledger_entries_fts;

                    CREATE VIRTUAL TABLE ledger_entries_fts USING fts5(
                        description,
                        payee,
                        category,
                        tags,
                        account,
                        content='ledger_entries',
                        content_rowid='id'
                    );

                    CREATE TRIGGER ledger_entries_ai AFTER INSERT ON ledger_entries BEGIN
                        INSERT INTO ledger_entries_fts(rowid, description, payee, category, tags, account)
                        VALUES (new.id, new.description, new.payee, new.category, new.tags, new.account);
                    END;

                    CREATE TRIGGER ledger_entries_ad AFTER DELETE ON ledger_entries BEGIN
                        INSERT INTO ledger_entries_fts(ledger_entries_fts, rowid, description, payee, category, tags, account)
                        VALUES ('delete', old.id, old.description, old.payee, old.category, old.tags, old.account);
                    END;

                    CREATE TRIGGER ledger_entries_au AFTER UPDATE ON ledger_entries BEGIN
                        INSERT INTO ledger_entries_fts(ledger_entries_fts, rowid, description, payee, category, tags, account)
                        VALUES ('delete', old.id, old.description, old.payee, old.category, old.tags, old.account);
                        INSERT INTO ledger_entries_fts(rowid, description, payee, category, tags, account)
                        VALUES (new.id, new.description, new.payee, new.category, new.tags, new.account);
                    END;

                    INSERT INTO ledger_entries_fts(ledger_entries_fts) VALUES('rebuild');
                    CREATE INDEX IF NOT EXISTS idx_ledger_import_hash ON ledger_entries(workspace_id, import_hash);
                    CREATE INDEX IF NOT EXISTS idx_ledger_reconcile ON ledger_entries(workspace_id, account, reconcile_status);
                    """,
                )
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (3, ?)",
                    (now,),
                )

    def get_pragmas(self) -> dict[str, Any]:
        """Return active SQLite performance PRAGMAs for diagnostics and tests."""
        with self.transaction() as conn:
            journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            synchronous = conn.execute("PRAGMA synchronous;").fetchone()[0]
            mmap_size = conn.execute("PRAGMA mmap_size;").fetchone()[0]
            foreign_keys = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
            return {
                "journal_mode": str(journal_mode).lower(),
                "synchronous": int(synchronous),
                "mmap_size": int(mmap_size),
                "foreign_keys": int(foreign_keys),
            }

    # ------------------------------------------------------------------
    # Workspaces
    # ------------------------------------------------------------------
    def list_workspaces(self) -> list[dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute("SELECT * FROM workspaces ORDER BY is_default DESC, id ASC").fetchall()
            return [dict(r) for r in rows]

    def create_workspace(self, name: str, color: str = "#0b72a8") -> dict[str, Any]:
        now = utc_now_iso()
        with self.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO workspaces (name, color, is_default, created_at) VALUES (?, ?, 0, ?)",
                (name.strip(), color, now),
            )
            row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    @staticmethod
    def _safe_json_loads(raw: Any, fallback: Any) -> Any:
        if raw is None:
            return fallback
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return fallback

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.transaction() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            if row is None:
                return default
            return self._safe_json_loads(row["value"], default)

    def set_setting(self, key: str, value: Any) -> dict[str, Any]:
        now = utc_now_iso()
        encoded = json.dumps(value)
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, encoded, now),
            )
        return {"key": key, "value": value, "updated_at": now}

    def get_all_settings(self) -> dict[str, Any]:
        with self.transaction() as conn:
            rows = conn.execute("SELECT key, value FROM settings ORDER BY key ASC").fetchall()
            return {r["key"]: self._safe_json_loads(r["value"], None) for r in rows}

    # ------------------------------------------------------------------
    # Chats + FTS5 Search
    # ------------------------------------------------------------------
    def add_chat_message(
        self,
        role: str,
        content: str,
        *,
        session_id: str = "default",
        mode: str = "friend",
        model: str = "",
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO chats (session_id, mode, role, content, model, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, mode, role, content, model, now),
            )
            row = conn.execute("SELECT * FROM chats WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def list_chats(self, session_id: str = "default", limit: int = 50) -> list[dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM chats WHERE session_id = ? ORDER BY id DESC LIMIT ?
                ) ORDER BY id ASC
                """,
                (session_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def search_chats(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        fts_query = _sanitize_fts_query(query)
        if not fts_query:
            return []
        with self.transaction() as conn:
            rows = conn.execute(
                """
                SELECT c.*, bm25(chats_fts) AS rank
                FROM chats_fts
                JOIN chats c ON c.id = chats_fts.rowid
                WHERE chats_fts MATCH ?
                ORDER BY rank ASC, c.id DESC
                LIMIT ?
                """,
                (fts_query, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------
    def create_task(
        self,
        title: str,
        *,
        start_date: str | None = None,
        days: int = 1,
        notes: str = "",
        priority: str = "normal",
        color: str = "",
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        effective_start = start_date or datetime.now().strftime("%Y-%m-%d")
        effective_days = max(1, int(days))
        with self.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO tasks (workspace_id, title, notes, start_date, days, done, priority, color, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?)
                """,
                (workspace_id, title.strip(), notes, effective_start, effective_days, priority, color, now, now),
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        with self.transaction() as conn:
            return _row_to_dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())

    def list_tasks(self, workspace_id: int | None = None, include_done: bool = True) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if workspace_id is not None:
            clauses.append("workspace_id = ?")
            params.append(workspace_id)
        if not include_done:
            clauses.append("done = 0")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM tasks {where} ORDER BY done ASC, start_date ASC, id ASC",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def update_task(self, task_id: int, **fields: Any) -> dict[str, Any] | None:
        allowed = {"title", "notes", "start_date", "days", "done", "priority", "color", "workspace_id"}
        updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if not updates:
            return self.get_task(task_id)
        if "days" in updates:
            updates["days"] = max(1, int(updates["days"]))
        if "done" in updates:
            updates["done"] = 1 if updates["done"] else 0
        updates["updated_at"] = utc_now_iso()
        assignments = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [task_id]
        with self.transaction() as conn:
            cur = conn.execute(f"UPDATE tasks SET {assignments} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            return dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())

    def delete_task(self, task_id: int) -> bool:
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Reminders
    # ------------------------------------------------------------------
    def create_reminder(
        self,
        title: str,
        due_at: str,
        *,
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO reminders (workspace_id, title, due_at, done, notified, created_at)
                VALUES (?, ?, ?, 0, 0, ?)
                """,
                (workspace_id, title.strip(), due_at, now),
            )
            row = conn.execute("SELECT * FROM reminders WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def get_reminder(self, reminder_id: int) -> dict[str, Any] | None:
        with self.transaction() as conn:
            return _row_to_dict(conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone())

    def list_reminders(self, workspace_id: int | None = None, include_done: bool = True) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if workspace_id is not None:
            clauses.append("workspace_id = ?")
            params.append(workspace_id)
        if not include_done:
            clauses.append("done = 0")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM reminders {where} ORDER BY done ASC, due_at ASC, id ASC",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def update_reminder(self, reminder_id: int, **fields: Any) -> dict[str, Any] | None:
        allowed = {"title", "due_at", "done", "notified", "workspace_id"}
        updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if not updates:
            return self.get_reminder(reminder_id)
        for flag in ("done", "notified"):
            if flag in updates:
                updates[flag] = 1 if updates[flag] else 0
        assignments = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [reminder_id]
        with self.transaction() as conn:
            cur = conn.execute(f"UPDATE reminders SET {assignments} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            return dict(conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone())

    def delete_reminder(self, reminder_id: int) -> bool:
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Workflow Graph (Nodes & Edges)
    # ------------------------------------------------------------------
    def create_workflow_node(
        self,
        title: str,
        *,
        kind: str = "task",
        x: float = 120.0,
        y: float = 120.0,
        notes: str = "",
        color: str = "",
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO workflow_nodes (workspace_id, title, kind, x, y, notes, color, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (workspace_id, title.strip(), kind, float(x), float(y), notes, color, now),
            )
            return dict(conn.execute("SELECT * FROM workflow_nodes WHERE id = ?", (cur.lastrowid,)).fetchone())

    def list_workflow_nodes(self, workspace_id: int = 1) -> list[dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM workflow_nodes WHERE workspace_id = ? ORDER BY id ASC",
                (workspace_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_workflow_node(self, node_id: int) -> dict[str, Any] | None:
        with self.transaction() as conn:
            return _row_to_dict(conn.execute("SELECT * FROM workflow_nodes WHERE id = ?", (node_id,)).fetchone())

    def update_workflow_node(self, node_id: int, **fields: Any) -> dict[str, Any] | None:
        allowed = {"title", "kind", "x", "y", "notes", "color"}
        updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if not updates:
            return self.get_workflow_node(node_id)
        for coord in ("x", "y"):
            if coord in updates:
                updates[coord] = float(updates[coord])
        assignments = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [node_id]
        with self.transaction() as conn:
            cur = conn.execute(f"UPDATE workflow_nodes SET {assignments} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            return dict(conn.execute("SELECT * FROM workflow_nodes WHERE id = ?", (node_id,)).fetchone())

    def delete_workflow_node(self, node_id: int) -> bool:
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM workflow_nodes WHERE id = ?", (node_id,))
            return cur.rowcount > 0

    def create_workflow_edge(
        self,
        source_id: int,
        target_id: int,
        *,
        label: str = "",
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO workflow_edges (workspace_id, source_id, target_id, label, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (workspace_id, source_id, target_id, label, now),
            )
            return dict(conn.execute("SELECT * FROM workflow_edges WHERE id = ?", (cur.lastrowid,)).fetchone())

    def list_workflow_edges(self, workspace_id: int = 1) -> list[dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM workflow_edges WHERE workspace_id = ? ORDER BY id ASC",
                (workspace_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_workflow_edges_for_node(self, node_id: int) -> list[dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM workflow_edges WHERE source_id = ? OR target_id = ? ORDER BY id ASC",
                (node_id, node_id),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_workflow_edge(self, edge_id: int) -> bool:
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM workflow_edges WHERE id = ?", (edge_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Memory Notes + FTS5 Search
    # ------------------------------------------------------------------
    def list_memory_notes(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM memory_notes ORDER BY pinned DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_memory_note(self, note_id: int) -> dict[str, Any] | None:
        with self.transaction() as conn:
            return _row_to_dict(conn.execute("SELECT * FROM memory_notes WHERE id = ?", (note_id,)).fetchone())

    def update_memory_note(self, note_id: int, **fields: Any) -> dict[str, Any] | None:
        allowed = {"title", "content", "tags", "pinned"}
        updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if not updates:
            return self.get_memory_note(note_id)
        if "title" in updates:
            updates["title"] = str(updates["title"]).strip()
        if "pinned" in updates:
            updates["pinned"] = 1 if updates["pinned"] else 0
        updates["updated_at"] = utc_now_iso()
        assignments = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [note_id]
        with self.transaction() as conn:
            cur = conn.execute(f"UPDATE memory_notes SET {assignments} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            return dict(conn.execute("SELECT * FROM memory_notes WHERE id = ?", (note_id,)).fetchone())

    def delete_memory_note(self, note_id: int) -> bool:
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM memory_notes WHERE id = ?", (note_id,))
            return cur.rowcount > 0
    def create_memory_note(
        self,
        title: str,
        content: str,
        *,
        tags: str = "",
        pinned: bool = False,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO memory_notes (title, content, tags, pinned, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title.strip(), content, tags, 1 if pinned else 0, now, now),
            )
            return dict(conn.execute("SELECT * FROM memory_notes WHERE id = ?", (cur.lastrowid,)).fetchone())

    def search_memory_notes(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        fts_query = _sanitize_fts_query(query)
        if not fts_query:
            return []
        with self.transaction() as conn:
            rows = conn.execute(
                """
                SELECT m.*, bm25(memory_notes_fts) AS rank
                FROM memory_notes_fts
                JOIN memory_notes m ON m.id = memory_notes_fts.rowid
                WHERE memory_notes_fts MATCH ?
                ORDER BY m.pinned DESC, rank ASC
                LIMIT ?
                """,
                (fts_query, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Personal Dictionary (used by Phase 5 Pure-Algorithm US/UK Grammar Engine)
    # ------------------------------------------------------------------
    def list_personal_dictionary(self) -> list[dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM personal_dictionary ORDER BY word COLLATE NOCASE ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_personal_dictionary_words(self) -> set[str]:
        with self.transaction() as conn:
            rows = conn.execute("SELECT word FROM personal_dictionary").fetchall()
            return {str(r["word"]).strip().lower() for r in rows if str(r["word"]).strip()}

    def add_personal_dictionary_word(self, word: str, notes: str = "") -> dict[str, Any]:
        cleaned = word.strip()
        if not cleaned:
            raise ValueError("Word cannot be empty.")
        now = utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO personal_dictionary (word, notes, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(word) DO UPDATE SET notes = excluded.notes
                """,
                (cleaned, notes.strip(), now),
            )
            row = conn.execute(
                "SELECT * FROM personal_dictionary WHERE word = ? COLLATE NOCASE",
                (cleaned,),
            ).fetchone()
            return dict(row)

    def delete_personal_dictionary_word(self, word: str) -> bool:
        cleaned = word.strip()
        if not cleaned:
            return False
        with self.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM personal_dictionary WHERE word = ? COLLATE NOCASE",
                (cleaned,),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Offline Lexicon + FTS5 Search (used by 6-Language Offline RBMT Translator)
    # ------------------------------------------------------------------
    def add_lexicon_entry(
        self,
        en: str,
        tl: str,
        hil: str,
        *,
        fr: str = "",
        es: str = "",
        ja: str = "",
        ja_romaji: str = "",
        pos: str = "noun",
        gender: str = "",
        notes: str = "",
        user_added: bool = True,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        en_c = en.strip().lower()
        tl_c = tl.strip().lower()
        hil_c = hil.strip().lower()
        fr_c = fr.strip().lower()
        es_c = es.strip().lower()
        ja_c = ja.strip()
        ja_romaji_c = ja_romaji.strip().lower()
        pos_c = pos.strip().lower() or "noun"
        gender_c = gender.strip().lower()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO lexicon (en, tl, hil, fr, es, ja, ja_romaji, pos, gender, notes, user_added, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(en, tl, hil, pos) DO UPDATE SET
                    fr = CASE WHEN excluded.fr != '' THEN excluded.fr ELSE lexicon.fr END,
                    es = CASE WHEN excluded.es != '' THEN excluded.es ELSE lexicon.es END,
                    ja = CASE WHEN excluded.ja != '' THEN excluded.ja ELSE lexicon.ja END,
                    ja_romaji = CASE WHEN excluded.ja_romaji != '' THEN excluded.ja_romaji ELSE lexicon.ja_romaji END,
                    gender = CASE WHEN excluded.gender != '' THEN excluded.gender ELSE lexicon.gender END,
                    notes = CASE WHEN excluded.notes != '' THEN excluded.notes ELSE lexicon.notes END,
                    user_added = MAX(lexicon.user_added, excluded.user_added)
                """,
                (
                    en_c,
                    tl_c,
                    hil_c,
                    fr_c,
                    es_c,
                    ja_c,
                    ja_romaji_c,
                    pos_c,
                    gender_c,
                    notes,
                    1 if user_added else 0,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM lexicon WHERE en = ? AND tl = ? AND hil = ? AND pos = ?",
                (en_c, tl_c, hil_c, pos_c),
            ).fetchone()
            return dict(row)

    def bulk_add_lexicon_entries(
        self,
        entries: list[tuple[str, str, str, str, str, str, str, str, str, str, int]],
    ) -> int:
        """Bulk insert/upsert lexicon entries in a single immediate transaction."""
        if not entries:
            return 0
        now = utc_now_iso()
        batch = [
            (
                en.strip().lower(),
                tl.strip().lower(),
                hil.strip().lower(),
                fr.strip().lower(),
                es.strip().lower(),
                ja.strip(),
                ja_romaji.strip().lower(),
                (pos.strip().lower() or "noun"),
                gender.strip().lower(),
                notes,
                1 if user_added else 0,
                now,
            )
            for (en, tl, hil, fr, es, ja, ja_romaji, pos, gender, notes, user_added) in entries
            if en.strip()
        ]
        if not batch:
            return 0
        with self.transaction(immediate=True) as conn:
            conn.executemany(
                """
                INSERT INTO lexicon (en, tl, hil, fr, es, ja, ja_romaji, pos, gender, notes, user_added, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(en, tl, hil, pos) DO UPDATE SET
                    fr = CASE WHEN excluded.fr != '' THEN excluded.fr ELSE lexicon.fr END,
                    es = CASE WHEN excluded.es != '' THEN excluded.es ELSE lexicon.es END,
                    ja = CASE WHEN excluded.ja != '' THEN excluded.ja ELSE lexicon.ja END,
                    ja_romaji = CASE WHEN excluded.ja_romaji != '' THEN excluded.ja_romaji ELSE lexicon.ja_romaji END,
                    gender = CASE WHEN excluded.gender != '' THEN excluded.gender ELSE lexicon.gender END,
                    notes = CASE WHEN excluded.notes != '' THEN excluded.notes ELSE lexicon.notes END,
                    user_added = MAX(lexicon.user_added, excluded.user_added)
                """,
                batch,
            )
        return len(batch)

    def lookup_lexicon_exact(self, lang: str, term: str) -> list[dict[str, Any]]:
        if lang not in LEXICON_LANG_COLUMNS:
            raise ValueError(f"Unsupported language code: {lang}")
        cleaned = term.strip() if lang == "ja" else term.strip().lower()
        if not cleaned:
            return []
        collate = "" if lang == "ja" else " COLLATE NOCASE"
        with self.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM lexicon WHERE {lang} = ?{collate} ORDER BY user_added DESC, id ASC",
                (cleaned,),
            ).fetchall()
            return [dict(r) for r in rows]

    def search_lexicon_fts(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        fts_query = _sanitize_fts_query(query)
        if not fts_query:
            return []
        with self.transaction() as conn:
            rows = conn.execute(
                """
                SELECT l.*, bm25(lexicon_fts) AS rank
                FROM lexicon_fts
                JOIN lexicon l ON l.id = lexicon_fts.rowid
                WHERE lexicon_fts MATCH ?
                ORDER BY l.user_added DESC, rank ASC
                LIMIT ?
                """,
                (fts_query, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_lexicon_phrases(self, lang: str) -> list[dict[str, Any]]:
        """Return multi-word (or multi-character JA) phrases for the given source language."""
        if lang not in LEXICON_LANG_COLUMNS:
            raise ValueError(f"Unsupported language code: {lang}")
        with self.transaction() as conn:
            if lang == "ja":
                rows = conn.execute(
                    "SELECT * FROM lexicon WHERE ja != '' AND pos = 'phrase' ORDER BY length(ja) DESC, user_added DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT * FROM lexicon WHERE {lang} != '' AND instr({lang}, ' ') > 0 ORDER BY length({lang}) DESC, user_added DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def list_lexicon_all(self, lang: str | None = None) -> list[dict[str, Any]]:
        """Return lexicon rows, optionally filtered to rows having a non-empty column for `lang`."""
        with self.transaction() as conn:
            if lang is not None:
                if lang not in LEXICON_LANG_COLUMNS:
                    raise ValueError(f"Unsupported language code: {lang}")
                rows = conn.execute(
                    f"SELECT * FROM lexicon WHERE {lang} != '' ORDER BY length({lang}) DESC, user_added DESC, id ASC"
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM lexicon ORDER BY user_added DESC, id ASC").fetchall()
            return [dict(r) for r in rows]

    def count_lexicon(self) -> int:
        with self.transaction() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM lexicon").fetchone()[0])

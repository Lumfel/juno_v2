"""Reversible double-entry accounting ledger, CoA, budgets, reconciliation, receipts & 1-click Undo.

Follows rules.md & phase.md (Phases 1 & 8):
- Stores exact integer minor units (`amount_cents` / `signed_cents`) — zero float drift.
- Supports both 1-line Simple Mode entries and multi-line Double-Entry Split entries enforcing
  `SUM(signed_cents) == 0`.
- Reversals append an immutable offsetting entry (`reverses_id`) + negated splits and link the
  original (`reversed_by_id`, `voided=1`).
- Typed Chart of Accounts (`asset`, `liability`, `equity`, `income`, `expense`), statement
  reconciliation (`uncleared` -> `cleared` -> `reconciled`), monthly category budgets with
  optional rollover, FTS5 search, running balances, and a file-backed Receipt Vault in
  `receipts/` (never SQLite blobs).
"""

from __future__ import annotations

import calendar
import io
import json
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .db import ROOT_DIR, JunoDatabase, _sanitize_fts_query, utc_now_iso

DEFAULT_RECEIPTS_DIR = ROOT_DIR / "receipts"
ALLOWED_RECEIPT_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}
MAX_RECEIPT_BYTES = 15 * 1024 * 1024  # 15 MB cap per receipt file

VALID_ACCOUNT_TYPES = ("asset", "liability", "equity", "income", "expense")
VALID_RECONCILE_STATUSES = ("uncleared", "cleared", "reconciled")

DEFAULT_CHART_OF_ACCOUNTS: tuple[tuple[str, str, str, str], ...] = (
    # (code, name, account_type, subtype)
    ("1000", "Cash", "asset", "cash"),
    ("1010", "Bank", "asset", "bank"),
    ("1020", "Savings", "asset", "savings"),
    ("2000", "Credit Card", "liability", "credit_card"),
    ("3000", "Opening Equity", "equity", "general"),
    ("4000", "Income:Salary", "income", "general"),
    ("4010", "Income:Freelance", "income", "general"),
    ("5000", "Expense:Groceries", "expense", "general"),
    ("5010", "Expense:Dining", "expense", "general"),
    ("5020", "Expense:Housing", "expense", "general"),
    ("5030", "Expense:Utilities", "expense", "general"),
    ("5040", "Expense:Transport", "expense", "general"),
    ("5050", "Expense:General", "expense", "general"),
)

ACCOUNTING_TEMPLATES: dict[str, dict[str, str]] = {
    "salary": {
        "label": "Salary / Paycheck",
        "kind": "income",
        "category": "Salary",
        "account": "Bank",
        "counter_account": "Income:Salary",
    },
    "freelance": {
        "label": "Freelance Income",
        "kind": "income",
        "category": "Freelance",
        "account": "Bank",
        "counter_account": "Income:Freelance",
    },
    "groceries": {
        "label": "Groceries",
        "kind": "expense",
        "category": "Food & Groceries",
        "account": "Cash",
        "counter_account": "Expense:Groceries",
    },
    "dining": {
        "label": "Dining & Coffee",
        "kind": "expense",
        "category": "Dining",
        "account": "Cash",
        "counter_account": "Expense:Dining",
    },
    "utilities": {
        "label": "Utilities & Internet",
        "kind": "expense",
        "category": "Utilities",
        "account": "Bank",
        "counter_account": "Expense:Utilities",
    },
    "rent": {
        "label": "Rent / Housing",
        "kind": "expense",
        "category": "Housing",
        "account": "Bank",
        "counter_account": "Expense:Housing",
    },
    "transport": {
        "label": "Transport & Fuel",
        "kind": "expense",
        "category": "Transport",
        "account": "Cash",
        "counter_account": "Expense:Transport",
    },
    "savings_transfer": {
        "label": "Savings Transfer",
        "kind": "transfer",
        "category": "Savings",
        "account": "Savings",
        "counter_account": "Bank",
    },
}


def validate_iso_date(value: str | None, *, default_today: bool = True) -> str:
    """Validate and normalize a strict `YYYY-MM-DD` calendar date."""
    if value is None or not str(value).strip():
        if default_today:
            return date.today().isoformat()
        raise ValueError("Date cannot be empty; expected YYYY-MM-DD.")
    raw = str(value).strip()
    if len(raw) != 10:
        raise ValueError(f"Invalid date '{raw}'. Expected strict YYYY-MM-DD format.")
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date '{raw}'. Expected strict YYYY-MM-DD format.") from exc


def _month_end_iso(month_ym: str) -> str:
    parts = month_ym.strip().split("-")
    if len(parts) != 2:
        raise ValueError(f"Invalid month '{month_ym}'. Expected YYYY-MM.")
    year, month = int(parts[0]), int(parts[1])
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-{last_day:02d}"


def _assert_period_open_in_conn(conn: Any, workspace_id: int, entry_date: str) -> None:
    """Enforce Phase 10 Fiscal Period Lock inside an active SQLite connection."""
    normalized = validate_iso_date(entry_date, default_today=False)
    tbl = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='ledger_closed_periods'"
    ).fetchone()
    if tbl is None:
        return
    row = conn.execute(
        """
        SELECT period_ym, lock_through_date FROM ledger_closed_periods
        WHERE workspace_id = ? AND lock_through_date >= ?
        ORDER BY lock_through_date DESC LIMIT 1
        """,
        (workspace_id, normalized),
    ).fetchone()
    if row is not None:
        raise ValueError(
            f"Fiscal period {row['period_ym']} is closed through {row['lock_through_date']}. "
            "Post adjusting entries in an open period or reopen the period first."
        )


def _prev_month_ym(month_ym: str) -> str:
    """Return previous `YYYY-MM` string cleanly."""
    parts = month_ym.split("-")
    year, month = int(parts[0]), int(parts[1])
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def _safe_json_loads(raw: Any, fallback: Any) -> Any:
    if raw is None:
        return fallback
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return fallback


class UndoManager:
    """1-click Undo stack backed by SQLite `undo_log` snapshots."""

    def __init__(self, db: JunoDatabase, *, receipts_dir: str | Path = DEFAULT_RECEIPTS_DIR) -> None:
        self.db = db
        self.receipts_dir = Path(receipts_dir)

    def record_in_conn(
        self,
        conn: Any,
        *,
        action: str,
        entity_type: str,
        entity_id: int | str,
        summary: str,
        before: dict[str, Any] | None,
        after: dict[str, Any] | None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO undo_log (action, entity_type, entity_id, summary, before_json, after_json, undone, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                action,
                entity_type,
                str(entity_id),
                summary,
                json.dumps(before) if before is not None else None,
                json.dumps(after) if after is not None else None,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM undo_log WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

    def record(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: int | str,
        summary: str,
        before: dict[str, Any] | None,
        after: dict[str, Any] | None,
    ) -> dict[str, Any]:
        with self.db.transaction(immediate=True) as conn:
            return self.record_in_conn(
                conn,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                summary=summary,
                before=before,
                after=after,
            )

    def list_entries(self, *, limit: int = 20, include_undone: bool = False) -> list[dict[str, Any]]:
        where = "" if include_undone else "WHERE undone = 0"
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM undo_log {where} ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def _unlink_receipt_files(self, filenames: list[str]) -> None:
        base = self.receipts_dir.resolve()
        for fname in filenames:
            clean = (fname or "").strip()
            if not clean:
                continue
            target = (self.receipts_dir / Path(clean).name).resolve()
            if base in target.parents and target.is_file():
                try:
                    target.unlink()
                except Exception:
                    pass

    def _undo_in_conn(self, conn: Any, undo_id: int, post_commit_unlinks: list[str]) -> dict[str, Any]:
        entry = conn.execute("SELECT * FROM undo_log WHERE id = ?", (undo_id,)).fetchone()
        if entry is None:
            raise ValueError(f"Undo entry #{undo_id} not found.")
        if int(entry["undone"]) == 1:
            raise ValueError(f"Undo entry #{undo_id} was already undone.")

        action = str(entry["action"])
        entity_type = str(entry["entity_type"])
        entity_id = str(entry["entity_id"])
        before = _safe_json_loads(entry["before_json"], None) if entry["before_json"] else None
        after = _safe_json_loads(entry["after_json"], None) if entry["after_json"] else None

        if entity_type == "task":
            self._restore_task(conn, action, int(entity_id), before)
        elif entity_type == "reminder":
            self._restore_reminder(conn, action, int(entity_id), before)
        elif entity_type == "setting":
            self._restore_setting(conn, entity_id, before)
        elif entity_type == "ledger_entry":
            self._restore_ledger(conn, action, int(entity_id), before, after, post_commit_unlinks)
        elif entity_type == "workflow_node":
            self._restore_workflow_node(conn, action, int(entity_id), before)
        else:
            raise ValueError(f"Unsupported undo entity type: {entity_type}")

        cur = conn.execute("UPDATE undo_log SET undone = 1 WHERE id = ? AND undone = 0", (undo_id,))
        if cur.rowcount != 1:
            raise ValueError(f"Undo entry #{undo_id} was already undone.")
        return {
            "undo_id": undo_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "summary": str(entry["summary"]),
            "restored": True,
        }

    def undo_last(self) -> dict[str, Any] | None:
        post_commit_unlinks: list[str] = []
        with self.db.transaction(immediate=True) as conn:
            row = conn.execute(
                "SELECT id FROM undo_log WHERE undone = 0 ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            result = self._undo_in_conn(conn, int(row["id"]), post_commit_unlinks)
        self._unlink_receipt_files(post_commit_unlinks)
        return result

    def undo_by_id(self, undo_id: int) -> dict[str, Any]:
        post_commit_unlinks: list[str] = []
        with self.db.transaction(immediate=True) as conn:
            result = self._undo_in_conn(conn, undo_id, post_commit_unlinks)
        self._unlink_receipt_files(post_commit_unlinks)
        return result

    @staticmethod
    def _restore_task(conn: Any, action: str, task_id: int, before: dict[str, Any] | None) -> None:
        if action == "create":
            conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        elif before is not None:
            conn.execute(
                """
                INSERT INTO tasks (id, workspace_id, title, notes, start_date, days, done, priority, color, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    workspace_id = excluded.workspace_id,
                    title = excluded.title,
                    notes = excluded.notes,
                    start_date = excluded.start_date,
                    days = excluded.days,
                    done = excluded.done,
                    priority = excluded.priority,
                    color = excluded.color,
                    updated_at = excluded.updated_at
                """,
                (
                    before["id"],
                    before["workspace_id"],
                    before["title"],
                    before["notes"],
                    before["start_date"],
                    before["days"],
                    before["done"],
                    before["priority"],
                    before["color"],
                    before["created_at"],
                    before["updated_at"],
                ),
            )

    @staticmethod
    def _restore_reminder(conn: Any, action: str, reminder_id: int, before: dict[str, Any] | None) -> None:
        if action == "create":
            conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        elif before is not None:
            conn.execute(
                """
                INSERT INTO reminders (id, workspace_id, title, due_at, done, notified, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    workspace_id = excluded.workspace_id,
                    title = excluded.title,
                    due_at = excluded.due_at,
                    done = excluded.done,
                    notified = excluded.notified
                """,
                (
                    before["id"],
                    before["workspace_id"],
                    before["title"],
                    before["due_at"],
                    before["done"],
                    before["notified"],
                    before["created_at"],
                ),
            )

    @staticmethod
    def _restore_setting(conn: Any, key: str, before: dict[str, Any] | None) -> None:
        if before is None or not before.get("existed", True):
            conn.execute("DELETE FROM settings WHERE key = ?", (key,))
        else:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, json.dumps(before["value"]), utc_now_iso()),
            )

    @staticmethod
    def _restore_ledger(
        conn: Any,
        action: str,
        entry_id: int,
        before: dict[str, Any] | None,
        after: dict[str, Any] | None,
        post_commit_unlinks: list[str],
    ) -> None:
        if action == "create":
            row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            if row is None:
                return
            _assert_period_open_in_conn(conn, int(row["workspace_id"]), str(row["entry_date"]))
            if str(row["reconcile_status"]) == "reconciled":
                raise ValueError(
                    f"Cannot undo reconciled ledger entry #{entry_id}; post a reversing entry instead."
                )
            rev_child = conn.execute(
                "SELECT id FROM ledger_entries WHERE reverses_id = ? LIMIT 1",
                (entry_id,),
            ).fetchone()
            if row["reversed_by_id"] is not None or rev_child is not None:
                raise ValueError(
                    f"Cannot undo ledger entry #{entry_id} because it has already been reversed; undo the reversal first."
                )
            rec_file = str(row["receipt_filename"] or "").strip()
            if rec_file:
                post_commit_unlinks.append(rec_file)
            # ON DELETE CASCADE removes any ledger_splits rows automatically
            conn.execute("DELETE FROM ledger_entries WHERE id = ?", (entry_id,))
        elif action == "reverse" and before is not None and after is not None:
            orig_id = int(before["id"])
            reversal_id = int(after["id"])
            orig_row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (orig_id,)).fetchone()
            rev_row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (reversal_id,)).fetchone()
            if orig_row is not None:
                _assert_period_open_in_conn(conn, int(orig_row["workspace_id"]), str(orig_row["entry_date"]))
                if str(orig_row["reconcile_status"]) == "reconciled":
                    raise ValueError(f"Cannot undo reversal of reconciled entry #{orig_id}.")
            if rev_row is not None:
                _assert_period_open_in_conn(conn, int(rev_row["workspace_id"]), str(rev_row["entry_date"]))
                if str(rev_row["reconcile_status"]) == "reconciled":
                    raise ValueError(f"Cannot undo reconciled reversal entry #{reversal_id}.")
                rec_file = str(rev_row["receipt_filename"] or "").strip()
                if rec_file:
                    post_commit_unlinks.append(rec_file)
            conn.execute(
                "UPDATE ledger_entries SET reversed_by_id = NULL, voided = 0 WHERE id = ?",
                (orig_id,),
            )
            conn.execute("DELETE FROM ledger_entries WHERE id = ?", (reversal_id,))

    @staticmethod
    def _restore_workflow_node(conn: Any, action: str, node_id: int, before: dict[str, Any] | None) -> None:
        if action == "create":
            conn.execute("DELETE FROM workflow_nodes WHERE id = ?", (node_id,))
        elif before is not None:
            conn.execute(
                """
                INSERT INTO workflow_nodes (id, workspace_id, title, kind, x, y, notes, color, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    workspace_id = excluded.workspace_id,
                    title = excluded.title,
                    kind = excluded.kind,
                    x = excluded.x,
                    y = excluded.y,
                    notes = excluded.notes,
                    color = excluded.color
                """,
                (
                    before["id"],
                    before["workspace_id"],
                    before["title"],
                    before["kind"],
                    before["x"],
                    before["y"],
                    before["notes"],
                    before["color"],
                    before["created_at"],
                ),
            )
            for edge in before.get("connected_edges") or []:
                src = int(edge["source_id"])
                tgt = int(edge["target_id"])
                exists_src = conn.execute("SELECT 1 FROM workflow_nodes WHERE id = ?", (src,)).fetchone()
                exists_tgt = conn.execute("SELECT 1 FROM workflow_nodes WHERE id = ?", (tgt,)).fetchone()
                if exists_src and exists_tgt:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO workflow_edges (id, workspace_id, source_id, target_id, label, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            edge["id"],
                            edge["workspace_id"],
                            src,
                            tgt,
                            edge.get("label", ""),
                            edge["created_at"],
                        ),
                    )


class LedgerService:
    """Reversible double-entry ledger, CoA, budgets, reconciliation & receipt vault."""

    def __init__(
        self,
        db: JunoDatabase,
        undo: UndoManager | None = None,
        *,
        receipts_dir: str | Path = DEFAULT_RECEIPTS_DIR,
    ) -> None:
        self.db = db
        self.receipts_dir = Path(receipts_dir)
        self.receipts_dir.mkdir(parents=True, exist_ok=True)
        self.undo = undo or UndoManager(db, receipts_dir=self.receipts_dir)
        if undo is not None:
            undo.receipts_dir = self.receipts_dir
        self.ensure_default_accounts(workspace_id=1)

    def get_templates(self) -> dict[str, dict[str, str]]:
        return dict(ACCOUNTING_TEMPLATES)

    # ------------------------------------------------------------------
    # Chart of Accounts (Typed: Asset / Liability / Equity / Income / Expense)
    # ------------------------------------------------------------------
    def ensure_default_accounts(self, workspace_id: int = 1) -> None:
        currency = str(self.db.get_setting("currency", "PHP")).upper()
        now = utc_now_iso()
        with self.db.transaction() as conn:
            count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM ledger_accounts WHERE workspace_id = ?",
                    (workspace_id,),
                ).fetchone()[0]
            )
            if count > 0:
                return
            for code, name, acct_type, subtype in DEFAULT_CHART_OF_ACCOUNTS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ledger_accounts (
                        workspace_id, code, name, account_type, subtype, currency,
                        opening_balance_cents, archived, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?)
                    """,
                    (workspace_id, code, name, acct_type, subtype, currency, now),
                )

    def list_accounts(
        self,
        *,
        workspace_id: int = 1,
        include_archived: bool = False,
        with_balances: bool = True,
    ) -> list[dict[str, Any]]:
        self.ensure_default_accounts(workspace_id)
        clause = "" if include_archived else "AND archived = 0"
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM ledger_accounts
                WHERE workspace_id = ? {clause}
                ORDER BY
                    CASE account_type
                        WHEN 'asset' THEN 1
                        WHEN 'liability' THEN 2
                        WHEN 'equity' THEN 3
                        WHEN 'income' THEN 4
                        ELSE 5
                    END,
                    code ASC,
                    name ASC
                """,
                (workspace_id,),
            ).fetchall()
            accounts = [dict(r) for r in rows]

        if with_balances:
            summary = self.summarize(workspace_id=workspace_id)
            bal_map = summary["account_balances_cents"]
            for a in accounts:
                a["balance_cents"] = int(bal_map.get(a["name"], a["opening_balance_cents"]))
        return accounts

    def create_account(
        self,
        *,
        name: str,
        account_type: str,
        code: str = "",
        subtype: str = "general",
        currency: str | None = None,
        opening_balance_cents: int = 0,
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        cleaned_name = name.strip()
        if not cleaned_name:
            raise ValueError("Account name cannot be empty.")
        resolved_type = account_type.strip().lower()
        if resolved_type not in VALID_ACCOUNT_TYPES:
            raise ValueError(f"Invalid account_type '{account_type}'. Must be one of {VALID_ACCOUNT_TYPES}.")
        resolved_curr = (currency or str(self.db.get_setting("currency", "PHP"))).upper()
        now = utc_now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO ledger_accounts (
                    workspace_id, code, name, account_type, subtype, currency,
                    opening_balance_cents, archived, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    workspace_id,
                    code.strip(),
                    cleaned_name,
                    resolved_type,
                    subtype.strip().lower() or "general",
                    resolved_curr,
                    int(opening_balance_cents),
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM ledger_accounts WHERE id = ?", (cur.lastrowid,)).fetchone()
            acct = dict(row)
        acct["balance_cents"] = int(acct["opening_balance_cents"])
        return acct

    def update_account(
        self,
        account_id: int,
        *,
        name: str | None = None,
        code: str | None = None,
        subtype: str | None = None,
        opening_balance_cents: int | None = None,
        archived: bool | None = None,
    ) -> dict[str, Any] | None:
        updates: dict[str, Any] = {}
        if name is not None and name.strip():
            updates["name"] = name.strip()
        if code is not None:
            updates["code"] = code.strip()
        if subtype is not None:
            updates["subtype"] = subtype.strip().lower() or "general"
        if opening_balance_cents is not None:
            updates["opening_balance_cents"] = int(opening_balance_cents)
        if archived is not None:
            updates["archived"] = 1 if archived else 0
        if not updates:
            with self.db.transaction() as conn:
                row = conn.execute("SELECT * FROM ledger_accounts WHERE id = ?", (account_id,)).fetchone()
                return dict(row) if row is not None else None

        assignments = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [account_id]
        with self.db.transaction() as conn:
            cur = conn.execute(f"UPDATE ledger_accounts SET {assignments} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM ledger_accounts WHERE id = ?", (account_id,)).fetchone()
            return dict(row)

    # ------------------------------------------------------------------
    # Simple Mode & Balanced Double-Entry Split Recording
    # ------------------------------------------------------------------
    def _enrich_entries(self, conn: Any, rows: list[Any]) -> list[dict[str, Any]]:
        entries = [dict(r) for r in rows]
        if not entries:
            return entries
        split_ids = [int(e["id"]) for e in entries if int(e.get("is_split", 0)) == 1]
        splits_by_entry: dict[int, list[dict[str, Any]]] = {}
        if split_ids:
            placeholders = ",".join("?" for _ in split_ids)
            s_rows = conn.execute(
                f"SELECT * FROM ledger_splits WHERE entry_id IN ({placeholders}) ORDER BY id ASC",
                split_ids,
            ).fetchall()
            for sr in s_rows:
                sd = dict(sr)
                splits_by_entry.setdefault(int(sd["entry_id"]), []).append(sd)
        for e in entries:
            e["splits"] = splits_by_entry.get(int(e["id"]), [])
            rec_file = str(e.get("receipt_filename") or "").strip()
            e["receipt_url"] = f"/receipts/{rec_file}" if rec_file else ""
        return entries

    def _assert_period_open(self, workspace_id: int, entry_date: str, conn: Any | None = None) -> None:
        """Enforce Phase 10 Fiscal Period Lock if `ledger_closed_periods` contains a lock >= `entry_date`."""
        if conn is not None:
            _assert_period_open_in_conn(conn, workspace_id, entry_date)
            return
        with self.db.transaction() as c:
            _assert_period_open_in_conn(c, workspace_id, entry_date)

    def _record_entry_in_conn(
        self,
        conn: Any,
        *,
        kind: str,
        amount_cents: int,
        description: str,
        category: str = "",
        account: str = "",
        counter_account: str = "",
        entry_date: str | None = None,
        currency: str | None = None,
        workspace_id: int = 1,
        template_key: str = "",
        payee: str = "",
        tags: str = "",
        reconcile_status: str = "uncleared",
        import_hash: str = "",
        record_undo: bool = True,
    ) -> dict[str, Any]:
        tpl = ACCOUNTING_TEMPLATES.get(template_key, {})
        resolved_kind = (kind or tpl.get("kind") or "expense").strip().lower()
        if resolved_kind not in ("income", "expense", "transfer"):
            raise ValueError(f"Invalid ledger entry kind: {resolved_kind}")
        if int(amount_cents) <= 0:
            raise ValueError("amount_cents must be a positive integer.")
        status = reconcile_status if reconcile_status in VALID_RECONCILE_STATUSES else "uncleared"

        resolved_category = category.strip() or tpl.get("category") or "General"
        resolved_account = account.strip() or tpl.get("account") or "Cash"
        resolved_counter = counter_account.strip() or tpl.get("counter_account") or (
            "Income:General" if resolved_kind == "income"
            else "Expense:General" if resolved_kind == "expense"
            else "Bank"
        )
        resolved_date = validate_iso_date(entry_date)
        _assert_period_open_in_conn(conn, workspace_id, resolved_date)
        if currency:
            resolved_currency = currency.strip().upper()
        else:
            srow = conn.execute("SELECT value FROM settings WHERE key = 'currency'").fetchone()
            resolved_currency = str(_safe_json_loads(srow["value"], "PHP") if srow else "PHP").upper()
        now = utc_now_iso()

        cur = conn.execute(
            """
            INSERT INTO ledger_entries (
                workspace_id, entry_date, kind, category, account, counter_account,
                description, amount_cents, currency, reverses_id, reversed_by_id,
                voided, template_key, payee, tags, reconcile_status, reconciled_at,
                receipt_filename, import_hash, is_split, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, 0, ?, ?, ?, ?, '', '', ?, 0, ?)
            """,
            (
                workspace_id,
                resolved_date,
                resolved_kind,
                resolved_category,
                resolved_account,
                resolved_counter,
                description.strip(),
                int(amount_cents),
                resolved_currency,
                template_key,
                payee.strip(),
                tags.strip(),
                status,
                import_hash.strip(),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (cur.lastrowid,)).fetchone()
        entry = self._enrich_entries(conn, [row])[0]

        if record_undo:
            undo_rec = self.undo.record_in_conn(
                conn,
                action="create",
                entity_type="ledger_entry",
                entity_id=entry["id"],
                summary=f"Recorded {resolved_kind} #{entry['id']} ({resolved_currency} {amount_cents / 100:.2f})",
                before=None,
                after=entry,
            )
            entry["undo_id"] = int(undo_rec["id"])
        return entry

    def record_entry(
        self,
        *,
        kind: str,
        amount_cents: int,
        description: str,
        category: str = "",
        account: str = "",
        counter_account: str = "",
        entry_date: str | None = None,
        currency: str | None = None,
        workspace_id: int = 1,
        template_key: str = "",
        payee: str = "",
        tags: str = "",
        reconcile_status: str = "uncleared",
        import_hash: str = "",
        record_undo: bool = True,
    ) -> dict[str, Any]:
        self.ensure_default_accounts(workspace_id)
        with self.db.transaction(immediate=True) as conn:
            return self._record_entry_in_conn(
                conn,
                kind=kind,
                amount_cents=amount_cents,
                description=description,
                category=category,
                account=account,
                counter_account=counter_account,
                entry_date=entry_date,
                currency=currency,
                workspace_id=workspace_id,
                template_key=template_key,
                payee=payee,
                tags=tags,
                reconcile_status=reconcile_status,
                import_hash=import_hash,
                record_undo=record_undo,
            )

    def record_split_entry(
        self,
        *,
        description: str,
        splits: list[dict[str, Any]],
        entry_date: str | None = None,
        currency: str | None = None,
        workspace_id: int = 1,
        payee: str = "",
        tags: str = "",
        kind: str = "expense",
        record_undo: bool = True,
    ) -> dict[str, Any]:
        """Record a multi-line balanced double-entry split transaction (`SUM(signed_cents) == 0`)."""
        self.ensure_default_accounts(workspace_id)
        if not splits or len(splits) < 2:
            raise ValueError("A split transaction requires at least 2 posting lines.")

        normalized_splits: list[dict[str, Any]] = []
        total_signed = 0
        debit_total = 0

        acct_types: dict[str, str] = {
            a["name"]: str(a["account_type"])
            for a in self.list_accounts(workspace_id=workspace_id, include_archived=True, with_balances=False)
        }

        for sp in splits:
            acct_name = str(sp.get("account_name") or "").strip()
            if not acct_name:
                raise ValueError("Every split line must specify an account_name.")
            signed = int(sp.get("signed_cents", 0))
            if signed == 0:
                raise ValueError(f"Split line for '{acct_name}' must have non-zero signed_cents.")
            acct_type = str(sp.get("account_type") or acct_types.get(acct_name) or "").strip().lower()
            if acct_type not in VALID_ACCOUNT_TYPES:
                if acct_name.startswith("Income:"):
                    acct_type = "income"
                elif acct_name.startswith("Expense:"):
                    acct_type = "expense"
                else:
                    acct_type = "asset"
            cat = str(sp.get("category") or "").strip() or (
                acct_name.split(":", 1)[1] if ":" in acct_name else "Split"
            )
            normalized_splits.append(
                {
                    "account_name": acct_name,
                    "account_type": acct_type,
                    "category": cat,
                    "memo": str(sp.get("memo") or "").strip(),
                    "signed_cents": signed,
                }
            )
            total_signed += signed
            if signed > 0:
                debit_total += signed

        if total_signed != 0:
            raise ValueError(
                f"Split transaction is unbalanced by {total_signed} cents (debits + credits must equal 0)."
            )

        resolved_kind = kind.strip().lower()
        if resolved_kind not in ("income", "expense", "transfer"):
            has_inc = any(s["account_type"] == "income" for s in normalized_splits)
            has_exp = any(s["account_type"] == "expense" for s in normalized_splits)
            resolved_kind = "income" if has_inc else ("expense" if has_exp else "transfer")

        primary_acct = next(
            (s["account_name"] for s in normalized_splits if s["account_type"] in ("asset", "liability")),
            normalized_splits[0]["account_name"],
        )
        counter_acct = next(
            (s["account_name"] for s in normalized_splits if s["account_name"] != primary_acct),
            normalized_splits[-1]["account_name"],
        )
        resolved_date = validate_iso_date(entry_date)
        resolved_currency = (currency or str(self.db.get_setting("currency", "PHP"))).upper()
        now = utc_now_iso()

        with self.db.transaction(immediate=True) as conn:
            _assert_period_open_in_conn(conn, workspace_id, resolved_date)
            cur = conn.execute(
                """
                INSERT INTO ledger_entries (
                    workspace_id, entry_date, kind, category, account, counter_account,
                    description, amount_cents, currency, reverses_id, reversed_by_id,
                    voided, template_key, payee, tags, reconcile_status, reconciled_at,
                    receipt_filename, import_hash, is_split, created_at
                )
                VALUES (?, ?, ?, 'Split', ?, ?, ?, ?, ?, NULL, NULL, 0, '', ?, ?, 'uncleared', '', '', '', 1, ?)
                """,
                (
                    workspace_id,
                    resolved_date,
                    resolved_kind,
                    primary_acct,
                    counter_acct,
                    description.strip(),
                    int(debit_total),
                    resolved_currency,
                    payee.strip(),
                    tags.strip(),
                    now,
                ),
            )
            entry_id = int(cur.lastrowid)
            for sp in normalized_splits:
                conn.execute(
                    """
                    INSERT INTO ledger_splits (entry_id, account_name, account_type, category, memo, signed_cents)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry_id,
                        sp["account_name"],
                        sp["account_type"],
                        sp["category"],
                        sp["memo"],
                        sp["signed_cents"],
                    ),
                )
            row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            entry = self._enrich_entries(conn, [row])[0]

            if record_undo:
                undo_rec = self.undo.record_in_conn(
                    conn,
                    action="create",
                    entity_type="ledger_entry",
                    entity_id=entry["id"],
                    summary=f"Recorded split {resolved_kind} #{entry['id']} ({len(normalized_splits)} lines)",
                    before=None,
                    after=entry,
                )
                entry["undo_id"] = int(undo_rec["id"])
        return entry

    def reverse_entry(
        self,
        entry_id: int,
        *,
        reason: str = "",
        reversal_date: str | None = None,
        record_undo: bool = True,
    ) -> dict[str, Any]:
        """Create an offsetting reversal entry (including negated splits) and mark original voided."""
        resolved_rev_date = validate_iso_date(reversal_date)
        now = utc_now_iso()
        with self.db.transaction(immediate=True) as conn:
            row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            if row is None:
                raise ValueError(f"Ledger entry #{entry_id} not found.")
            original = self._enrich_entries(conn, [row])[0]
            if original["reverses_id"] is not None:
                raise ValueError(f"Ledger entry #{entry_id} is already a reversal entry.")
            if original["reversed_by_id"] is not None or int(original["voided"]) == 1:
                raise ValueError(f"Ledger entry #{entry_id} has already been reversed.")

            # Enforce fiscal period close on both original and reversal dates
            _assert_period_open_in_conn(conn, int(original["workspace_id"]), str(original["entry_date"]))
            _assert_period_open_in_conn(conn, int(original["workspace_id"]), resolved_rev_date)

            rev_desc = f"Reversal of #{entry_id}: {original['description']}".strip()
            if reason.strip():
                rev_desc = f"{rev_desc} ({reason.strip()})"

            cur = conn.execute(
                """
                INSERT INTO ledger_entries (
                    workspace_id, entry_date, kind, category, account, counter_account,
                    description, amount_cents, currency, reverses_id, reversed_by_id,
                    voided, template_key, payee, tags, reconcile_status, reconciled_at,
                    receipt_filename, import_hash, is_split, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 0, ?, ?, ?, 'uncleared', '', '', '', ?, ?)
                """,
                (
                    original["workspace_id"],
                    resolved_rev_date,
                    original["kind"],
                    original["category"],
                    original["account"],
                    original["counter_account"],
                    rev_desc,
                    -int(original["amount_cents"]),
                    original["currency"],
                    entry_id,
                    original["template_key"],
                    original.get("payee", ""),
                    original.get("tags", ""),
                    int(original.get("is_split", 0)),
                    now,
                ),
            )
            reversal_id = int(cur.lastrowid)
            if int(original.get("is_split", 0)) == 1:
                for sp in original.get("splits", []):
                    conn.execute(
                        """
                        INSERT INTO ledger_splits (entry_id, account_name, account_type, category, memo, signed_cents)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            reversal_id,
                            sp["account_name"],
                            sp["account_type"],
                            sp["category"],
                            f"Reversal: {sp['memo']}".strip(": "),
                            -int(sp["signed_cents"]),
                        ),
                    )

            conn.execute(
                "UPDATE ledger_entries SET reversed_by_id = ?, voided = 1 WHERE id = ?",
                (reversal_id, entry_id),
            )
            rev_row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (reversal_id,)).fetchone()
            reversal = self._enrich_entries(conn, [rev_row])[0]

            if record_undo:
                undo_rec = self.undo.record_in_conn(
                    conn,
                    action="reverse",
                    entity_type="ledger_entry",
                    entity_id=entry_id,
                    summary=f"Reversed ledger entry #{entry_id} with #{reversal['id']}",
                    before=original,
                    after=reversal,
                )
                reversal["undo_id"] = int(undo_rec["id"])
        return reversal

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            return self._enrich_entries(conn, [row])[0] if row is not None else None

    def list_entries(self, *, workspace_id: int = 1, include_reversed: bool = True) -> list[dict[str, Any]]:
        clause = "" if include_reversed else "AND voided = 0 AND reverses_id IS NULL"
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM ledger_entries WHERE workspace_id = ? {clause} ORDER BY entry_date DESC, id DESC",
                (workspace_id,),
            ).fetchall()
            return self._enrich_entries(conn, rows)

    def _entry_account_delta(self, entry: dict[str, Any], account_name: str) -> int:
        if int(entry.get("is_split", 0)) == 1:
            return sum(
                int(sp["signed_cents"])
                for sp in entry.get("splits", [])
                if sp["account_name"] == account_name
            )
        amt = int(entry["amount_cents"])
        kind = str(entry["kind"])
        acct = str(entry["account"])
        counter = str(entry["counter_account"])
        if kind == "income":
            return amt if acct == account_name else 0
        if kind == "expense":
            return -amt if acct == account_name else 0
        if kind == "transfer":
            delta = 0
            if acct == account_name:
                delta += amt
            if counter == account_name:
                delta -= amt
            return delta
        return 0

    def query_entries(
        self,
        *,
        workspace_id: int = 1,
        q: str = "",
        date_from: str = "",
        date_to: str = "",
        account: str = "",
        category: str = "",
        kind: str = "",
        reconcile_status: str = "",
        tag: str = "",
        include_reversed: bool = True,
        sort_by: str = "entry_date",
        sort_dir: str = "desc",
    ) -> list[dict[str, Any]]:
        """Excel-grade filterable/sortable ledger query with FTS5 search & running balances."""
        self.ensure_default_accounts(workspace_id)
        clauses: list[str] = ["l.workspace_id = ?"]
        params: list[Any] = [workspace_id]
        join_sql = ""

        fts_q = _sanitize_fts_query(q.strip()) if q.strip() else ""
        if fts_q:
            join_sql = "JOIN ledger_entries_fts fts ON fts.rowid = l.id"
            clauses.append("ledger_entries_fts MATCH ?")
            params.append(fts_q)

        if not include_reversed:
            clauses.append("l.voided = 0 AND l.reverses_id IS NULL")
        if date_from.strip():
            clauses.append("l.entry_date >= ?")
            params.append(date_from.strip())
        if date_to.strip():
            clauses.append("l.entry_date <= ?")
            params.append(date_to.strip())
        if account.strip():
            acct_v = account.strip()
            clauses.append(
                "(l.account = ? OR l.counter_account = ? OR EXISTS (SELECT 1 FROM ledger_splits s WHERE s.entry_id = l.id AND s.account_name = ?))"
            )
            params.extend([acct_v, acct_v, acct_v])
        if category.strip():
            cat_v = category.strip()
            clauses.append(
                "(l.category = ? OR EXISTS (SELECT 1 FROM ledger_splits s WHERE s.entry_id = l.id AND s.category = ?))"
            )
            params.extend([cat_v, cat_v])
        if kind.strip() in ("income", "expense", "transfer"):
            clauses.append("l.kind = ?")
            params.append(kind.strip())
        if reconcile_status.strip() in VALID_RECONCILE_STATUSES:
            clauses.append("l.reconcile_status = ?")
            params.append(reconcile_status.strip())
        if tag.strip():
            clauses.append("LOWER(l.tags) LIKE ?")
            params.append(f"%{tag.strip().lower()}%")

        with self.db.transaction() as conn:
            rows = conn.execute(
                f"""
                SELECT l.* FROM ledger_entries l
                {join_sql}
                WHERE {' AND '.join(clauses)}
                ORDER BY l.entry_date ASC, l.id ASC
                """,
                params,
            ).fetchall()
            entries = self._enrich_entries(conn, rows)

            # Compute chronological running balance
            opening = 0
            if account.strip():
                arow = conn.execute(
                    "SELECT opening_balance_cents FROM ledger_accounts WHERE workspace_id = ? AND name = ?",
                    (workspace_id, account.strip()),
                ).fetchone()
                if arow is not None:
                    opening = int(arow["opening_balance_cents"])

        running = opening
        for e in entries:
            if account.strip():
                delta = self._entry_account_delta(e, account.strip())
            else:
                if int(e.get("is_split", 0)) == 1:
                    delta = sum(
                        int(sp["signed_cents"])
                        for sp in e.get("splits", [])
                        if sp["account_type"] in ("asset", "liability")
                    )
                elif e["kind"] == "income":
                    delta = int(e["amount_cents"])
                elif e["kind"] == "expense":
                    delta = -int(e["amount_cents"])
                else:
                    delta = 0
            running += delta
            e["running_balance_cents"] = running

        # Apply requested sort order
        reverse = sort_dir.lower() != "asc"
        if sort_by == "amount_cents":
            entries.sort(key=lambda x: (int(x["amount_cents"]), int(x["id"])), reverse=reverse)
        elif sort_by == "category":
            entries.sort(key=lambda x: (str(x["category"]).lower(), str(x["entry_date"])), reverse=reverse)
        elif sort_by == "account":
            entries.sort(key=lambda x: (str(x["account"]).lower(), str(x["entry_date"])), reverse=reverse)
        else:
            entries.sort(key=lambda x: (str(x["entry_date"]), int(x["id"])), reverse=reverse)

        return entries

    # ------------------------------------------------------------------
    # Statement Reconciliation (`uncleared` -> `cleared` -> `reconciled`)
    # ------------------------------------------------------------------
    def set_reconcile_status(self, entry_id: int, status: str) -> dict[str, Any] | None:
        if status not in VALID_RECONCILE_STATUSES:
            raise ValueError(f"Invalid reconcile status '{status}'.")
        now = utc_now_iso() if status == "reconciled" else ""
        with self.db.transaction(immediate=True) as conn:
            existing = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            if existing is None:
                return None
            _assert_period_open_in_conn(conn, int(existing["workspace_id"]), str(existing["entry_date"]))
            conn.execute(
                "UPDATE ledger_entries SET reconcile_status = ?, reconciled_at = ? WHERE id = ?",
                (status, now, entry_id),
            )
            row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            return self._enrich_entries(conn, [row])[0]

    def reconcile_account(
        self,
        *,
        workspace_id: int = 1,
        account_name: str,
        statement_date: str,
        statement_balance_cents: int,
        entry_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        """Verify cleared balance matches bank statement ending balance; lock to `reconciled` when 0 diff."""
        self.ensure_default_accounts(workspace_id)
        stmt_date = validate_iso_date(statement_date, default_today=False)
        entries = self.query_entries(
            workspace_id=workspace_id,
            account=account_name,
            date_to=stmt_date,
            include_reversed=True,
            sort_by="entry_date",
            sort_dir="asc",
        )
        with self.db.transaction(immediate=True) as conn:
            _assert_period_open_in_conn(conn, workspace_id, stmt_date)
            arow = conn.execute(
                "SELECT opening_balance_cents FROM ledger_accounts WHERE workspace_id = ? AND name = ?",
                (workspace_id, account_name),
            ).fetchone()
            opening = int(arow["opening_balance_cents"]) if arow is not None else 0

            selected_ids = set(int(x) for x in entry_ids) if entry_ids is not None else None
            cleared_balance = opening
            to_lock: list[int] = []

            for e in entries:
                eid = int(e["id"])
                st = str(e.get("reconcile_status", "uncleared"))
                if st == "reconciled":
                    cleared_balance += self._entry_account_delta(e, account_name)
                elif (selected_ids is not None and eid in selected_ids) or (selected_ids is None and st == "cleared"):
                    _assert_period_open_in_conn(conn, workspace_id, str(e["entry_date"]))
                    cleared_balance += self._entry_account_delta(e, account_name)
                    to_lock.append(eid)

            discrepancy = int(statement_balance_cents) - cleared_balance
            if discrepancy != 0:
                raise ValueError(
                    f"Reconciliation discrepancy of {discrepancy / 100:.2f} (statement {statement_balance_cents / 100:.2f} vs cleared {cleared_balance / 100:.2f})."
                )

            now = utc_now_iso()
            for eid in to_lock:
                conn.execute(
                    "UPDATE ledger_entries SET reconcile_status = 'reconciled', reconciled_at = ? WHERE id = ?",
                    (now, eid),
                )
            cur = conn.execute(
                """
                INSERT INTO ledger_reconciliations (
                    workspace_id, account_name, statement_date, statement_balance_cents,
                    reconciled_balance_cents, entry_count, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'locked', ?)
                """,
                (
                    workspace_id,
                    account_name,
                    stmt_date,
                    int(statement_balance_cents),
                    cleared_balance,
                    len(to_lock),
                    now,
                ),
            )
            rec = dict(
                conn.execute("SELECT * FROM ledger_reconciliations WHERE id = ?", (cur.lastrowid,)).fetchone()
            )
        rec["locked_entry_ids"] = to_lock
        rec["discrepancy_cents"] = 0
        return rec

    # ------------------------------------------------------------------
    # Monthly Category Budgets & Rollover
    # ------------------------------------------------------------------
    def upsert_budget(
        self,
        *,
        workspace_id: int = 1,
        month_ym: str,
        category: str,
        budget_cents: int,
        rollover: bool = False,
        notes: str = "",
    ) -> dict[str, Any]:
        cat = category.strip()
        if not cat:
            raise ValueError("Budget category cannot be empty.")
        if int(budget_cents) < 0:
            raise ValueError("budget_cents must be >= 0.")
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ledger_budgets (workspace_id, month_ym, category, budget_cents, rollover, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(workspace_id, month_ym, category) DO UPDATE SET
                    budget_cents = excluded.budget_cents,
                    rollover = excluded.rollover,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (workspace_id, month_ym.strip(), cat, int(budget_cents), 1 if rollover else 0, notes.strip(), now, now),
            )
            row = conn.execute(
                "SELECT * FROM ledger_budgets WHERE workspace_id = ? AND month_ym = ? AND category = ?",
                (workspace_id, month_ym.strip(), cat),
            ).fetchone()
            return dict(row)

    def delete_budget(self, budget_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM ledger_budgets WHERE id = ?", (budget_id,))
            return cur.rowcount > 0

    def _category_expense_for_month(self, workspace_id: int, month_ym: str) -> dict[str, int]:
        entries = self.query_entries(
            workspace_id=workspace_id,
            date_from=f"{month_ym}-01",
            date_to=_month_end_iso(month_ym),
            include_reversed=True,
        )
        spent: dict[str, int] = {}
        for e in entries:
            if int(e.get("is_split", 0)) == 1:
                for sp in e.get("splits", []):
                    if sp["account_type"] == "expense":
                        cat = str(sp["category"])
                        spent[cat] = spent.get(cat, 0) + int(sp["signed_cents"])
            elif e["kind"] == "expense":
                cat = str(e["category"])
                spent[cat] = spent.get(cat, 0) + int(e["amount_cents"])
        return spent

    def get_budget_progress(self, *, workspace_id: int = 1, month_ym: str) -> dict[str, Any]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM ledger_budgets WHERE workspace_id = ? AND month_ym = ? ORDER BY category ASC",
                (workspace_id, month_ym),
            ).fetchall()
            budgets = [dict(r) for r in rows]

            prev_ym = _prev_month_ym(month_ym)
            prev_rows = conn.execute(
                "SELECT * FROM ledger_budgets WHERE workspace_id = ? AND month_ym = ?",
                (workspace_id, prev_ym),
            ).fetchall()
            prev_map = {str(r["category"]): dict(r) for r in prev_rows}

        spent_curr = self._category_expense_for_month(workspace_id, month_ym)
        spent_prev = self._category_expense_for_month(workspace_id, prev_ym) if prev_map else {}

        items: list[dict[str, Any]] = []
        total_budget = 0
        total_spent = 0

        for b in budgets:
            cat = str(b["category"])
            base_budget = int(b["budget_cents"])
            rollover_cents = 0
            if int(b["rollover"]) == 1 and cat in prev_map:
                rollover_cents = int(prev_map[cat]["budget_cents"]) - int(spent_prev.get(cat, 0))
            effective_budget = max(0, base_budget + rollover_cents)
            actual = int(spent_curr.get(cat, 0))
            remaining = effective_budget - actual
            pct = round((actual / effective_budget) * 100.0, 1) if effective_budget > 0 else (100.0 if actual > 0 else 0.0)

            total_budget += effective_budget
            total_spent += actual
            items.append(
                {
                    **b,
                    "rollover_cents": rollover_cents,
                    "effective_budget_cents": effective_budget,
                    "spent_cents": actual,
                    "remaining_cents": remaining,
                    "percent_used": pct,
                    "overspent": actual > effective_budget,
                }
            )

        return {
            "workspace_id": workspace_id,
            "month_ym": month_ym,
            "items": items,
            "total_budget_cents": total_budget,
            "total_spent_cents": total_spent,
            "total_remaining_cents": total_budget - total_spent,
        }

    # ------------------------------------------------------------------
    # File-Backed Receipt Vault (`receipts/`, never SQLite blobs)
    # ------------------------------------------------------------------
    def attach_receipt(self, entry_id: int, raw_bytes: bytes, filename: str) -> dict[str, Any]:
        if not raw_bytes:
            raise ValueError("Uploaded receipt file is empty.")
        if len(raw_bytes) > MAX_RECEIPT_BYTES:
            raise ValueError("Receipt exceeds 15 MB size limit.")
        ext = Path(filename or "").suffix.lower()
        if ext not in ALLOWED_RECEIPT_EXTS:
            raise ValueError(f"Unsupported receipt file type '{ext}'. Allowed: {sorted(ALLOWED_RECEIPT_EXTS)}")

        if ext == ".pdf":
            if not raw_bytes[:5] == b"%PDF-":
                raise ValueError("Uploaded PDF receipt has an invalid PDF header.")
        else:
            from PIL import Image, UnidentifiedImageError

            allowed_img_formats = {
                ".png": "PNG",
                ".jpg": "JPEG",
                ".jpeg": "JPEG",
                ".webp": "WEBP",
            }
            expected_fmt = allowed_img_formats.get(ext)
            try:
                with Image.open(io.BytesIO(raw_bytes)) as im_v:
                    im_v.verify()
                with Image.open(io.BytesIO(raw_bytes)) as im_f:
                    detected_fmt = (im_f.format or "").upper()
            except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
                raise ValueError("Uploaded receipt is not a valid image file.") from exc
            if expected_fmt and detected_fmt != expected_fmt:
                raise ValueError(
                    f"Receipt image format '{detected_fmt or 'unknown'}' does not match extension '{ext}'."
                )

        new_name = f"receipt_{entry_id}_{uuid.uuid4().hex[:10]}{ext}"
        dest = (self.receipts_dir / new_name).resolve()
        if self.receipts_dir.resolve() not in dest.parents:
            raise ValueError("Invalid receipt path.")

        old_file = ""
        wrote_file = False
        try:
            with self.db.transaction(immediate=True) as conn:
                existing = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
                if existing is None:
                    raise LookupError(f"Ledger entry #{entry_id} not found.")
                _assert_period_open_in_conn(conn, int(existing["workspace_id"]), str(existing["entry_date"]))
                old_file = str(existing["receipt_filename"] or "").strip()
                dest.write_bytes(raw_bytes)
                wrote_file = True
                conn.execute(
                    "UPDATE ledger_entries SET receipt_filename = ? WHERE id = ?",
                    (new_name, entry_id),
                )
                row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
                updated = self._enrich_entries(conn, [row])[0]
        except Exception:
            if wrote_file and dest.is_file():
                try:
                    dest.unlink()
                except Exception:
                    pass
            raise

        if old_file:
            old_path = (self.receipts_dir / Path(old_file).name).resolve()
            if self.receipts_dir.resolve() in old_path.parents and old_path.is_file():
                try:
                    old_path.unlink()
                except Exception:
                    pass
        return updated

    def remove_receipt(self, entry_id: int) -> dict[str, Any] | None:
        old_file = ""
        with self.db.transaction(immediate=True) as conn:
            existing = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            if existing is None:
                return None
            _assert_period_open_in_conn(conn, int(existing["workspace_id"]), str(existing["entry_date"]))
            old_file = str(existing["receipt_filename"] or "").strip()
            conn.execute("UPDATE ledger_entries SET receipt_filename = '' WHERE id = ?", (entry_id,))
            row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,)).fetchone()
            updated = self._enrich_entries(conn, [row])[0]
        if old_file:
            old_path = (self.receipts_dir / Path(old_file).name).resolve()
            if self.receipts_dir.resolve() in old_path.parents and old_path.is_file():
                try:
                    old_path.unlink()
                except Exception:
                    pass
        return updated

    # ------------------------------------------------------------------
    # Summary (Simple + Split + Chart of Accounts Net Worth)
    # ------------------------------------------------------------------
    def summarize(self, *, workspace_id: int = 1) -> dict[str, Any]:
        """Compute net income, expense, account balances, category totals, and Net Worth."""
        self.ensure_default_accounts(workspace_id)
        with self.db.transaction() as conn:
            acct_rows = conn.execute(
                "SELECT name, account_type, opening_balance_cents FROM ledger_accounts WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchall()

        acct_types: dict[str, str] = {}
        account_balances: dict[str, int] = {}
        for r in acct_rows:
            name = str(r["name"])
            acct_types[name] = str(r["account_type"])
            ob = int(r["opening_balance_cents"])
            if ob != 0:
                account_balances[name] = ob

        entries = self.list_entries(workspace_id=workspace_id, include_reversed=True)
        income_cents = 0
        expense_cents = 0
        category_totals: dict[str, int] = {}
        split_count = 0

        for e in entries:
            if int(e.get("is_split", 0)) == 1:
                split_count += 1
                for sp in e.get("splits", []):
                    signed = int(sp["signed_cents"])
                    sname = str(sp["account_name"])
                    stype = str(sp["account_type"])
                    scat = str(sp["category"])
                    if stype == "income":
                        # Credit (-signed) increases income
                        income_cents += -signed
                        category_totals[scat] = category_totals.get(scat, 0) + (-signed)
                    elif stype == "expense":
                        # Debit (+signed) increases expense
                        expense_cents += signed
                        category_totals[scat] = category_totals.get(scat, 0) + signed
                    else:
                        account_balances[sname] = account_balances.get(sname, 0) + signed
                continue

            amt = int(e["amount_cents"])
            kind = str(e["kind"])
            acct = str(e["account"])
            counter = str(e["counter_account"])
            cat = str(e["category"])

            if kind == "income":
                income_cents += amt
                account_balances[acct] = account_balances.get(acct, 0) + amt
                category_totals[cat] = category_totals.get(cat, 0) + amt
            elif kind == "expense":
                expense_cents += amt
                account_balances[acct] = account_balances.get(acct, 0) - amt
                category_totals[cat] = category_totals.get(cat, 0) + amt
            elif kind == "transfer":
                account_balances[acct] = account_balances.get(acct, 0) + amt
                account_balances[counter] = account_balances.get(counter, 0) - amt

        assets_cents = 0
        liabilities_cents = 0
        for name, bal in account_balances.items():
            atype = acct_types.get(name, "asset")
            if atype == "liability":
                # Liability balances held as negative (credit) -> express positive debt magnitude
                liabilities_cents += -bal
            elif atype == "asset":
                assets_cents += bal

        return {
            "workspace_id": workspace_id,
            "total_income_cents": income_cents,
            "total_expense_cents": expense_cents,
            "net_cents": income_cents - expense_cents,
            "assets_cents": assets_cents,
            "liabilities_cents": liabilities_cents,
            "net_worth_cents": assets_cents - liabilities_cents,
            "account_balances_cents": account_balances,
            "category_totals_cents": category_totals,
            "entry_count": len(entries),
            "split_entry_count": split_count,
        }

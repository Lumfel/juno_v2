r"""Deterministic Ledger Automation (Phase 9): Rules, Duplicate-Safe Bank Importer, Recurring & Forecast.

Zero AI dependency, 100% offline SQLite storage:
- `ledger_rules`: priority-ordered auto-categorization rules (`contains`, `starts_with`, `regex`)
- `ledger_imports`: SHA-256 deduplication fingerprints for CSV & `.xlsx` bank statement imports
- `ledger_recurring`: recurring income/bills (`weekly`, `biweekly`, `monthly`, `quarterly`, `yearly`)
  with optional Juno `reminders` sync + 1-click Post Due + 30/60/90-day Cash-Flow Forecast & What-If simulator
"""

from __future__ import annotations

import calendar
import csv
import hashlib
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from .db import JunoDatabase, _exec_sql_statements, utc_now_iso
from .ledger import LedgerService, validate_iso_date

VALID_MATCH_FIELDS = ("description", "payee")
VALID_MATCH_TYPES = ("contains", "starts_with", "regex")

_MAX_RULE_REGEX_LEN = 128
_BACKREF_RE = re.compile(r"\\(?:[1-9]|k<)|\(\?P=")
_NESTED_QUANT_RE = re.compile(
    r"\((?:[^()\\]|\\.)*(?:[+*]|\{\d*,\d*\})(?:[^()\\]|\\.)*\)\s*(?:[+*?]|\{\d*,\d*\})"
)
_QUANT_ALT_RE = re.compile(r"\([^)]*\|[^)]*\)\s*[+*{]")


def _validate_safe_rule_regex(pat: str) -> None:
    """Reject ReDoS-prone regex patterns (oversized, backreferences, nested quantifiers, or quantified alternations)."""
    if len(pat) > _MAX_RULE_REGEX_LEN:
        raise ValueError(f"Regex pattern exceeds maximum length ({_MAX_RULE_REGEX_LEN} chars).")
    if _BACKREF_RE.search(pat):
        raise ValueError("Regex backreferences are not permitted in ledger rules.")
    if _NESTED_QUANT_RE.search(pat):
        raise ValueError("Nested quantifiers are not permitted in ledger rules (ReDoS guard).")
    if _QUANT_ALT_RE.search(pat):
        raise ValueError("Quantified alternation groups are not permitted in ledger rules (ReDoS guard).")
    depth = 0
    quant_at_depth: dict[int, bool] = {}
    alt_at_depth: dict[int, bool] = {}
    escaped = False
    in_class = False
    for idx, ch in enumerate(pat):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "[" and not in_class:
            in_class = True
            continue
        if ch == "]" and in_class:
            in_class = False
            continue
        if in_class:
            continue
        if ch == "(":
            depth += 1
            quant_at_depth[depth] = False
            alt_at_depth[depth] = False
        elif ch == ")":
            had_inner_quant = quant_at_depth.get(depth, False)
            had_inner_alt = alt_at_depth.get(depth, False)
            depth = max(0, depth - 1)
            j = idx + 1
            while j < len(pat) and pat[j].isspace():
                j += 1
            nxt = pat[j] if j < len(pat) else ""
            if had_inner_quant and nxt in ("+", "*", "{"):
                raise ValueError("Nested quantifiers are not permitted in ledger rules (ReDoS guard).")
            if had_inner_alt and nxt in ("+", "*", "{"):
                raise ValueError("Quantified alternation groups are not permitted in ledger rules (ReDoS guard).")
            if depth > 0 and (had_inner_quant or nxt in ("+", "*", "{")):
                quant_at_depth[depth] = True
            if depth > 0 and had_inner_alt:
                alt_at_depth[depth] = True
        elif ch in ("+", "*", "{") and depth > 0:
            quant_at_depth[depth] = True
        elif ch == "|" and depth > 0:
            alt_at_depth[depth] = True
    try:
        re.compile(pat)
    except re.error as exc:
        raise ValueError(f"Invalid regex pattern: {exc}") from exc
VALID_FREQUENCIES = ("weekly", "biweekly", "monthly", "quarterly", "yearly")

AUTOMATION_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ledger_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1,
    priority INTEGER NOT NULL DEFAULT 100,
    name TEXT NOT NULL,
    match_field TEXT NOT NULL DEFAULT 'description',
    match_type TEXT NOT NULL DEFAULT 'contains',
    pattern TEXT NOT NULL,
    set_category TEXT NOT NULL DEFAULT '',
    set_account TEXT NOT NULL DEFAULT '',
    set_kind TEXT NOT NULL DEFAULT '',
    set_tags TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger_imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1,
    import_hash TEXT NOT NULL,
    entry_id INTEGER,
    source_filename TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(workspace_id, import_hash)
);

CREATE TABLE IF NOT EXISTS ledger_recurring (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'expense',
    amount_cents INTEGER NOT NULL,
    category TEXT NOT NULL DEFAULT 'General',
    account TEXT NOT NULL DEFAULT 'Bank',
    counter_account TEXT NOT NULL DEFAULT '',
    payee TEXT NOT NULL DEFAULT '',
    frequency TEXT NOT NULL DEFAULT 'monthly',
    next_due_date TEXT NOT NULL,
    auto_remind INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    last_posted_at TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ledger_rules_ws ON ledger_rules(workspace_id, priority ASC, id ASC);
CREATE INDEX IF NOT EXISTS idx_ledger_recurring_ws ON ledger_recurring(workspace_id, next_due_date ASC);
"""

_SPACE_RE = re.compile(r"\s+")
_NUM_CLEAN_RE = re.compile(r"[^0-9.\-()]")
_CELL_REF_RE = re.compile(r"^([A-Za-z]+)")


def _col_ref_to_index(cell_ref: str) -> int | None:
    m = _CELL_REF_RE.match((cell_ref or "").strip())
    if not m:
        return None
    idx = 0
    for ch in m.group(1).upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def compute_import_hash(workspace_id: int, entry_date: str, amount_cents: int, description: str) -> str:
    norm_desc = _SPACE_RE.sub(" ", (description or "").strip().lower())
    raw = f"{workspace_id}|{entry_date[:10]}|{int(amount_cents)}|{norm_desc}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _parse_money_to_cents(raw: str) -> int | None:
    s = (raw or "").strip()
    if not s:
        return None
    cleaned = _NUM_CLEAN_RE.sub("", s)
    if not cleaned:
        return None
    neg = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        neg = True
        cleaned = cleaned[1:-1]
    elif cleaned.startswith("-"):
        neg = True
        cleaned = cleaned[1:]
    try:
        dec = (Decimal(cleaned) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        val = int(dec)
        return -val if neg else val
    except (InvalidOperation, ValueError):
        return None


def _parse_any_date(raw: str) -> str:
    s = (raw or "").strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%m-%d-%Y", "%b %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s[:18], fmt).date().isoformat()
        except ValueError:
            continue
    return date.today().isoformat()


def _advance_date(d: date, frequency: str) -> date:
    if frequency == "weekly":
        return d + timedelta(days=7)
    if frequency == "biweekly":
        return d + timedelta(days=14)
    if frequency == "quarterly":
        months = 3
    elif frequency == "yearly":
        months = 12
    else:
        months = 1
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    last_day = calendar.monthrange(y, m)[1]
    return date(y, m, min(d.day, last_day))


def _read_xlsx_rows(raw_bytes: bytes) -> list[list[str]]:
    """Lightweight stdlib `.xlsx` first-sheet reader (zero extra dependencies)."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    parts = [t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"]
                    shared.append("".join(parts))

        sheet_name = None
        for cand in ("xl/worksheets/sheet1.xml",):
            if cand in zf.namelist():
                sheet_name = cand
                break
        if sheet_name is None:
            sheets = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            if not sheets:
                raise ValueError("No worksheet found inside .xlsx archive.")
            sheet_name = sheets[0]

        sroot = ET.fromstring(zf.read(sheet_name))
        out_rows: list[list[str]] = []
        for row_el in sroot.iter():
            if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                continue
            vals: list[str] = []
            for c_el in row_el:
                if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                    continue
                col_idx = _col_ref_to_index(c_el.attrib.get("r", ""))
                ctype = c_el.attrib.get("t", "")
                val_txt = ""
                if ctype == "inlineStr":
                    val_txt = "".join(t.text or "" for t in c_el.iter() if t.tag.endswith("}t") or t.tag == "t")
                else:
                    v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                    if v_el is not None and v_el.text is not None:
                        if ctype == "s":
                            idx = int(v_el.text)
                            val_txt = shared[idx] if 0 <= idx < len(shared) else ""
                        else:
                            val_txt = v_el.text
                cleaned_val = val_txt.strip()
                if col_idx is not None:
                    while len(vals) < col_idx:
                        vals.append("")
                    if col_idx < len(vals):
                        vals[col_idx] = cleaned_val
                    else:
                        vals.append(cleaned_val)
                else:
                    vals.append(cleaned_val)
            if any(vals):
                out_rows.append(vals)
        return out_rows


class LedgerAutomationService:
    """Rules, CSV/XLSX deduplicated bank statement import, recurring schedules & cash-flow forecast."""

    def __init__(self, db: JunoDatabase, ledger: LedgerService) -> None:
        self.db = db
        self.ledger = ledger
        self._init_schema()

    def _init_schema(self) -> None:
        with self.db.transaction(immediate=True) as conn:
            _exec_sql_statements(conn, AUTOMATION_SCHEMA_SQL)

    # ------------------------------------------------------------------
    # 1. Deterministic Auto-Categorization Rules
    # ------------------------------------------------------------------
    def list_rules(self, *, workspace_id: int = 1) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM ledger_rules WHERE workspace_id = ? ORDER BY priority ASC, id ASC",
                (workspace_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_rule(
        self,
        *,
        name: str,
        pattern: str,
        match_field: str = "description",
        match_type: str = "contains",
        set_category: str = "",
        set_account: str = "",
        set_kind: str = "",
        set_tags: str = "",
        priority: int = 100,
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        pat = (pattern or "").strip()
        if not pat:
            raise ValueError("Rule pattern cannot be empty.")
        mf = match_field if match_field in VALID_MATCH_FIELDS else "description"
        mt = match_type if match_type in VALID_MATCH_TYPES else "contains"
        if mt == "regex":
            _validate_safe_rule_regex(pat)
        now = utc_now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO ledger_rules (
                    workspace_id, priority, name, match_field, match_type, pattern,
                    set_category, set_account, set_kind, set_tags, enabled, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    workspace_id,
                    int(priority),
                    (name or pat).strip(),
                    mf,
                    mt,
                    pat,
                    set_category.strip(),
                    set_account.strip(),
                    set_kind.strip().lower(),
                    set_tags.strip(),
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM ledger_rules WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def delete_rule(self, rule_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM ledger_rules WHERE id = ?", (rule_id,))
            return cur.rowcount > 0

    def match_rule(
        self,
        *,
        workspace_id: int = 1,
        description: str = "",
        payee: str = "",
    ) -> dict[str, Any] | None:
        rules = self.list_rules(workspace_id=workspace_id)
        for r in rules:
            if not int(r.get("enabled", 1)):
                continue
            target = (payee if r["match_field"] == "payee" else description) or ""
            pat = str(r["pattern"])
            mt = str(r["match_type"])
            matched = False
            if mt == "contains":
                matched = pat.lower() in target.lower()
            elif mt == "starts_with":
                matched = target.lower().startswith(pat.lower())
            elif mt == "regex":
                try:
                    matched = bool(re.search(pat, target[:256], re.IGNORECASE))
                except re.error:
                    matched = False
            if matched:
                return r
        return None

    # ------------------------------------------------------------------
    # 2. Duplicate-Safe Bank Statement Importer (CSV & `.xlsx`)
    # ------------------------------------------------------------------
    def _existing_hashes(self, workspace_id: int) -> set[str]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT import_hash FROM ledger_imports WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchall()
            return {str(r["import_hash"]) for r in rows}

    def preview_import(
        self,
        *,
        workspace_id: int = 1,
        raw_bytes: bytes,
        filename: str = "statement.csv",
        default_account: str = "Bank",
    ) -> dict[str, Any]:
        if not raw_bytes:
            raise ValueError("Uploaded statement file is empty.")
        ext = Path(filename or "").suffix.lower()
        if ext == ".xlsx":
            from backend.api._uploads import validate_zip_bomb

            validate_zip_bomb(raw_bytes, label="Uploaded .xlsx")
            try:
                matrix = _read_xlsx_rows(raw_bytes)
            except Exception as exc:
                raise ValueError(f"Invalid .xlsx file: {exc}") from exc
        else:
            text = raw_bytes.decode("utf-8-sig", errors="replace")
            reader = csv.reader(io.StringIO(text))
            matrix = [[c.strip() for c in r] for r in reader if any(c.strip() for c in r)]

        if len(matrix) < 2:
            raise ValueError("Statement must contain a header row and at least one transaction row.")

        headers = [h.strip().lower() for h in matrix[0]]

        def _find_col(*names: str) -> int:
            for nm in names:
                for idx, h in enumerate(headers):
                    if nm == h or nm in h:
                        return idx
            return -1

        c_date = _find_col("date", "posted", "txn_date")
        c_desc = _find_col("description", "memo", "narrative", "details", "title")
        c_payee = _find_col("payee", "merchant", "vendor")
        c_amt = _find_col("amount", "amt", "value")
        c_debit = _find_col("debit", "withdrawal", "outflow")
        c_credit = _find_col("credit", "deposit", "inflow")
        c_cat = _find_col("category", "cat")
        c_acct = _find_col("account", "acct")

        if c_desc < 0 and c_payee >= 0:
            c_desc = c_payee
        if c_desc < 0:
            raise ValueError("Could not detect a Description/Memo column in the uploaded statement.")
        if c_amt < 0 and c_debit < 0 and c_credit < 0:
            raise ValueError("Could not detect an Amount or Debit/Credit column in the uploaded statement.")

        existing = self._existing_hashes(workspace_id)
        seen_in_file: set[str] = set()
        parsed_rows: list[dict[str, Any]] = []

        for r_idx, row in enumerate(matrix[1:], start=1):
            def _cell(i: int) -> str:
                return row[i].strip() if 0 <= i < len(row) else ""

            desc = _cell(c_desc) or _cell(c_payee)
            if not desc:
                continue
            payee = _cell(c_payee)
            edate = _parse_any_date(_cell(c_date)) if c_date >= 0 else date.today().isoformat()

            kind = "expense"
            amount_cents = 0
            if c_amt >= 0:
                signed = _parse_money_to_cents(_cell(c_amt))
                if signed is None or signed == 0:
                    continue
                kind = "income" if signed > 0 else "expense"
                amount_cents = abs(signed)
            else:
                dr = _parse_money_to_cents(_cell(c_debit)) if c_debit >= 0 else None
                cr = _parse_money_to_cents(_cell(c_credit)) if c_credit >= 0 else None
                if cr and abs(cr) > 0:
                    kind = "income"
                    amount_cents = abs(cr)
                elif dr and abs(dr) > 0:
                    kind = "expense"
                    amount_cents = abs(dr)
                else:
                    continue

            category = _cell(c_cat) or ("Income" if kind == "income" else "General")
            account = _cell(c_acct) or default_account
            tags = ""
            matched_rule_name = ""

            rule = self.match_rule(workspace_id=workspace_id, description=desc, payee=payee)
            if rule is not None:
                matched_rule_name = str(rule["name"])
                if rule["set_category"]:
                    category = str(rule["set_category"])
                if rule["set_account"]:
                    account = str(rule["set_account"])
                if rule["set_kind"] in ("income", "expense", "transfer"):
                    kind = str(rule["set_kind"])
                if rule["set_tags"]:
                    tags = str(rule["set_tags"])

            signed_for_hash = amount_cents if kind == "income" else -amount_cents
            ihash = compute_import_hash(workspace_id, edate, signed_for_hash, desc)
            is_dup = (ihash in existing) or (ihash in seen_in_file)
            seen_in_file.add(ihash)

            parsed_rows.append(
                {
                    "row_num": r_idx,
                    "entry_date": edate,
                    "description": desc,
                    "payee": payee,
                    "kind": kind,
                    "amount_cents": amount_cents,
                    "category": category,
                    "account": account,
                    "tags": tags,
                    "matched_rule": matched_rule_name,
                    "import_hash": ihash,
                    "is_duplicate": is_dup,
                }
            )

        dup_count = sum(1 for r in parsed_rows if r["is_duplicate"])
        return {
            "filename": filename,
            "total_rows": len(parsed_rows),
            "new_rows": len(parsed_rows) - dup_count,
            "duplicate_rows": dup_count,
            "rows": parsed_rows,
        }

    def commit_import(
        self,
        *,
        workspace_id: int = 1,
        rows: list[dict[str, Any]],
        source_filename: str = "statement.csv",
    ) -> dict[str, Any]:
        self.ledger.ensure_default_accounts(workspace_id)
        imported: list[dict[str, Any]] = []
        skipped = 0
        now = utc_now_iso()

        with self.db.transaction(immediate=True) as conn:
            for r in rows:
                if r.get("is_duplicate"):
                    skipped += 1
                    continue
                edate = validate_iso_date(str(r.get("entry_date") or date.today().isoformat()))
                desc = str(r.get("description") or "").strip()
                kind = str(r.get("kind") or "expense")
                amt = int(r.get("amount_cents") or 0)
                if not desc or amt <= 0:
                    continue
                signed_for_hash = amt if kind == "income" else -amt
                ihash = str(r.get("import_hash") or compute_import_hash(workspace_id, edate, signed_for_hash, desc))

                # Atomically claim the import fingerprint first inside BEGIN IMMEDIATE
                claim = conn.execute(
                    """
                    INSERT OR IGNORE INTO ledger_imports (workspace_id, import_hash, entry_id, source_filename, created_at)
                    VALUES (?, ?, NULL, ?, ?)
                    """,
                    (workspace_id, ihash, source_filename, now),
                )
                if claim.rowcount == 0:
                    skipped += 1
                    continue

                entry = self.ledger._record_entry_in_conn(
                    conn,
                    kind=kind,
                    amount_cents=amt,
                    description=desc,
                    category=str(r.get("category") or "General"),
                    account=str(r.get("account") or "Bank"),
                    entry_date=edate,
                    workspace_id=workspace_id,
                    payee=str(r.get("payee") or ""),
                    tags=str(r.get("tags") or ""),
                    import_hash=ihash,
                    record_undo=True,
                )
                conn.execute(
                    "UPDATE ledger_imports SET entry_id = ? WHERE workspace_id = ? AND import_hash = ?",
                    (int(entry["id"]), workspace_id, ihash),
                )
                imported.append(entry)

        return {
            "imported_count": len(imported),
            "skipped_duplicates": skipped,
            "entries": imported,
        }

    # ------------------------------------------------------------------
    # 3. Recurring Schedules & 30/60/90-Day Cash-Flow Forecast + What-If
    # ------------------------------------------------------------------
    def list_recurring(self, *, workspace_id: int = 1, active_only: bool = True) -> list[dict[str, Any]]:
        clause = "AND active = 1" if active_only else ""
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM ledger_recurring WHERE workspace_id = ? {clause} ORDER BY next_due_date ASC, id ASC",
                (workspace_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_recurring(
        self,
        *,
        title: str,
        kind: str = "expense",
        amount_cents: int,
        category: str = "General",
        account: str = "Bank",
        counter_account: str = "",
        payee: str = "",
        frequency: str = "monthly",
        next_due_date: str | None = None,
        auto_remind: bool = False,
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        cleaned = (title or "").strip()
        if not cleaned:
            raise ValueError("Recurring title cannot be empty.")
        if int(amount_cents) <= 0:
            raise ValueError("amount_cents must be positive.")
        freq = frequency if frequency in VALID_FREQUENCIES else "monthly"
        due = _parse_any_date(next_due_date) if next_due_date else date.today().isoformat()
        now = utc_now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO ledger_recurring (
                    workspace_id, title, kind, amount_cents, category, account, counter_account,
                    payee, frequency, next_due_date, auto_remind, active, last_posted_at, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '', ?)
                """,
                (
                    workspace_id,
                    cleaned,
                    kind if kind in ("income", "expense", "transfer") else "expense",
                    int(amount_cents),
                    category.strip() or "General",
                    account.strip() or "Bank",
                    counter_account.strip(),
                    payee.strip(),
                    freq,
                    due,
                    1 if auto_remind else 0,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM ledger_recurring WHERE id = ?", (cur.lastrowid,)).fetchone()
            rec = dict(row)

        if auto_remind:
            self.db.create_reminder(
                title=f"Bill Due: {cleaned} ({int(amount_cents) / 100:.2f})",
                due_at=f"{due}T09:00:00",
                workspace_id=workspace_id,
            )
        return rec

    def delete_recurring(self, recurring_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM ledger_recurring WHERE id = ?", (recurring_id,))
            return cur.rowcount > 0

    def post_due_recurring(
        self,
        *,
        workspace_id: int = 1,
        as_of_date: str | None = None,
    ) -> dict[str, Any]:
        self.ledger.ensure_default_accounts(workspace_id)
        cutoff = datetime.strptime(_parse_any_date(as_of_date) if as_of_date else date.today().isoformat(), "%Y-%m-%d").date()
        posted: list[dict[str, Any]] = []
        reminders_to_create: list[tuple[str, str]] = []
        now = utc_now_iso()

        with self.db.transaction(immediate=True) as conn:
            schedules = conn.execute(
                "SELECT * FROM ledger_recurring WHERE workspace_id = ? AND active = 1 ORDER BY next_due_date ASC, id ASC",
                (workspace_id,),
            ).fetchall()

            for sched_row in schedules:
                sched = dict(sched_row)
                orig_due_str = str(sched["next_due_date"])[:10]
                due = datetime.strptime(orig_due_str, "%Y-%m-%d").date()
                due_dates: list[date] = []
                while due <= cutoff and len(due_dates) < 12:
                    due_dates.append(due)
                    due = _advance_date(due, str(sched["frequency"]))

                if not due_dates:
                    continue

                # Optimistic compare-and-swap inside BEGIN IMMEDIATE to prevent double-posting
                upd = conn.execute(
                    "UPDATE ledger_recurring SET next_due_date = ?, last_posted_at = ? WHERE id = ? AND next_due_date = ?",
                    (due.isoformat(), now, int(sched["id"]), str(sched["next_due_date"])),
                )
                if upd.rowcount != 1:
                    continue

                for d_item in due_dates:
                    entry = self.ledger._record_entry_in_conn(
                        conn,
                        kind=str(sched["kind"]),
                        amount_cents=int(sched["amount_cents"]),
                        description=str(sched["title"]),
                        category=str(sched["category"]),
                        account=str(sched["account"]),
                        counter_account=str(sched["counter_account"]),
                        entry_date=d_item.isoformat(),
                        workspace_id=workspace_id,
                        payee=str(sched["payee"]),
                        tags="recurring",
                        record_undo=True,
                    )
                    posted.append(entry)

                if int(sched.get("auto_remind", 0)) == 1:
                    reminders_to_create.append(
                        (
                            f"Bill Due: {sched['title']} ({int(sched['amount_cents']) / 100:.2f})",
                            f"{due.isoformat()}T09:00:00",
                        )
                    )

        for rem_title, rem_due in reminders_to_create:
            self.db.create_reminder(title=rem_title, due_at=rem_due, workspace_id=workspace_id)

        return {"posted_count": len(posted), "entries": posted}

    def cashflow_forecast(
        self,
        *,
        workspace_id: int = 1,
        days: int = 90,
        monthly_income_delta_cents: int = 0,
        monthly_expense_delta_cents: int = 0,
    ) -> dict[str, Any]:
        horizon = max(7, min(365, int(days)))
        today = date.today()
        end_date = today + timedelta(days=horizon)

        summary = self.ledger.summarize(workspace_id=workspace_id)
        starting_cash = int(summary["assets_cents"])
        schedules = self.list_recurring(workspace_id=workspace_id, active_only=True)

        events: list[dict[str, Any]] = []
        for sched in schedules:
            due = datetime.strptime(str(sched["next_due_date"])[:10], "%Y-%m-%d").date()
            while due < today:
                due = _advance_date(due, str(sched["frequency"]))
            while due <= end_date:
                kind = str(sched["kind"])
                amt = int(sched["amount_cents"])
                delta = amt if kind == "income" else (-amt if kind == "expense" else 0)
                if delta != 0:
                    events.append(
                        {
                            "date": due.isoformat(),
                            "title": str(sched["title"]),
                            "kind": kind,
                            "delta_cents": delta,
                            "category": str(sched["category"]),
                        }
                    )
                due = _advance_date(due, str(sched["frequency"]))

        # Optional deterministic What-If monthly adjustment checkpoints (day 30, 60, 90...)
        net_whatif = int(monthly_income_delta_cents) - int(monthly_expense_delta_cents)
        if net_whatif != 0:
            step = 30
            while step <= horizon:
                d_wi = today + timedelta(days=step)
                events.append(
                    {
                        "date": d_wi.isoformat(),
                        "title": "What-If Monthly Adjustment",
                        "kind": "income" if net_whatif > 0 else "expense",
                        "delta_cents": net_whatif,
                        "category": "What-If",
                    }
                )
                step += 30

        events.sort(key=lambda ev: ev["date"])

        # Build timeline points (sampled cleanly every 5 days + start/end)
        events_by_date: dict[str, int] = {}
        for ev in events:
            events_by_date[ev["date"]] = events_by_date.get(ev["date"], 0) + int(ev["delta_cents"])

        running = starting_cash
        lowest = starting_cash
        day_30 = starting_cash
        day_60 = starting_cash
        day_90 = starting_cash
        points: list[dict[str, Any]] = []

        for offset in range(0, horizon + 1):
            cur = today + timedelta(days=offset)
            iso = cur.isoformat()
            running += events_by_date.get(iso, 0)
            if running < lowest:
                lowest = running
            if offset == min(30, horizon):
                day_30 = running
            if offset == min(60, horizon):
                day_60 = running
            if offset == min(90, horizon):
                day_90 = running
            if offset == 0 or offset == horizon or offset % 5 == 0 or iso in events_by_date:
                points.append({"day": offset, "date": iso, "balance_cents": running})

        return {
            "workspace_id": workspace_id,
            "horizon_days": horizon,
            "starting_cash_cents": starting_cash,
            "day_30_cents": day_30,
            "day_60_cents": day_60,
            "day_90_cents": day_90,
            "ending_cash_cents": running,
            "lowest_cash_cents": lowest,
            "events": events,
            "points": points,
        }

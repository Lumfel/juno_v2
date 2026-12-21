r"""Phase 10 Advanced Ledger Controls: Offline Multi-Currency FX, Period Close Lock & Cross-Suite Publishing.

Strictly offline & integer-exact:
- `ledger_fx_rates`: stores exchange rates as `rate_micros` (rate * 1_000_000) to avoid float drift.
- `ledger_closed_periods`: locks fiscal months (`YYYY-MM`) so entries on or before the closing date
  cannot be back-dated or mutated; corrections must be posted as audited entries in an open period.
- Cross-suite publishing:
  - `publish_report_to_word(...)` -> creates a formatted Juno Word Pro review document (`.docx`-ready)
  - `publish_report_to_slides(...)` -> creates a 4-slide Juno Slides Pro executive deck (`.pptx`-ready)
"""

from __future__ import annotations

import calendar
import html
from datetime import date, datetime
from typing import Any

from .db import JunoDatabase, _exec_sql_statements, utc_now_iso
from .decks import DecksService
from .documents import DocumentsService
from .ledger import LedgerService, validate_iso_date
from .ledger_automation import LedgerAutomationService
from .ledger_reports import LedgerReportsService

FX_SCALE = 1_000_000


def _round_div_half_up(numerator: int, denominator: int) -> int:
    """Symmetric integer half-up division (exact for positive and negative minor units)."""
    if numerator == 0:
        return 0
    sign = 1 if numerator > 0 else -1
    return sign * ((abs(numerator) * 2 + denominator) // (2 * denominator))

ADVANCED_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ledger_fx_rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1,
    from_currency TEXT NOT NULL,
    to_currency TEXT NOT NULL,
    rate_micros INTEGER NOT NULL,
    effective_date TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(workspace_id, from_currency, to_currency, effective_date)
);

CREATE TABLE IF NOT EXISTS ledger_closed_periods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL DEFAULT 1,
    period_ym TEXT NOT NULL,
    lock_through_date TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    closed_at TEXT NOT NULL,
    UNIQUE(workspace_id, period_ym)
);

CREATE INDEX IF NOT EXISTS idx_fx_pair ON ledger_fx_rates(workspace_id, from_currency, to_currency, effective_date DESC);
CREATE INDEX IF NOT EXISTS idx_closed_periods ON ledger_closed_periods(workspace_id, lock_through_date DESC);
"""


def _last_day_of_ym(period_ym: str) -> str:
    parts = period_ym.strip().split("-")
    if len(parts) != 2:
        raise ValueError("period_ym must be formatted as YYYY-MM.")
    y, m = int(parts[0]), int(parts[1])
    if not (1970 <= y <= 2200 and 1 <= m <= 12):
        raise ValueError("Invalid period_ym year or month.")
    last_d = calendar.monthrange(y, m)[1]
    return f"{y:04d}-{m:02d}-{last_d:02d}"


def _fmt_money(cents: int, currency: str = "") -> str:
    prefix = f"{currency} " if currency else ""
    return f"{prefix}{cents / 100:,.2f}"


class LedgerAdvancedService:
    """Offline Multi-Currency FX, Fiscal Period Close Lock, and Word/Slides cross-suite publishing."""

    def __init__(
        self,
        db: JunoDatabase,
        ledger: LedgerService,
        reports: LedgerReportsService,
        automation: LedgerAutomationService,
        *,
        documents: DocumentsService | None = None,
        decks: DecksService | None = None,
    ) -> None:
        self.db = db
        self.ledger = ledger
        self.reports = reports
        self.automation = automation
        self.documents = documents
        self.decks = decks
        self._init_schema()

    def _init_schema(self) -> None:
        with self.db.transaction(immediate=True) as conn:
            _exec_sql_statements(conn, ADVANCED_SCHEMA_SQL)

    # ------------------------------------------------------------------
    # 1. Offline Multi-Currency FX (Integer `rate_micros` = rate * 1_000_000)
    # ------------------------------------------------------------------
    def list_fx_rates(self, *, workspace_id: int = 1) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT * FROM ledger_fx_rates
                WHERE workspace_id = ?
                ORDER BY effective_date DESC, from_currency ASC, to_currency ASC
                """,
                (workspace_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["rate"] = round(int(d["rate_micros"]) / FX_SCALE, 6)
                out.append(d)
            return out

    def set_fx_rate(
        self,
        *,
        from_currency: str,
        to_currency: str,
        rate: float | None = None,
        rate_micros: int | None = None,
        effective_date: str | None = None,
        notes: str = "",
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        fc = (from_currency or "").strip().upper()
        tc = (to_currency or "").strip().upper()
        if len(fc) < 3 or len(tc) < 3 or fc == tc:
            raise ValueError("Provide two distinct 3-letter currency codes (e.g. USD -> PHP).")
        micros = int(rate_micros) if rate_micros is not None else int(round(float(rate or 0) * FX_SCALE))
        if micros <= 0:
            raise ValueError("FX rate must be positive.")
        eff = validate_iso_date(effective_date)
        now = utc_now_iso()
        with self.db.transaction(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO ledger_fx_rates (
                    workspace_id, from_currency, to_currency, rate_micros, effective_date, notes, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(workspace_id, from_currency, to_currency, effective_date) DO UPDATE SET
                    rate_micros = excluded.rate_micros,
                    notes = excluded.notes
                """,
                (workspace_id, fc, tc, micros, eff, notes.strip(), now),
            )
            row = conn.execute(
                """
                SELECT * FROM ledger_fx_rates
                WHERE workspace_id = ? AND from_currency = ? AND to_currency = ? AND effective_date = ?
                """,
                (workspace_id, fc, tc, eff),
            ).fetchone()
            d = dict(row)
            d["rate"] = round(int(d["rate_micros"]) / FX_SCALE, 6)
            return d

    def delete_fx_rate(self, rate_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM ledger_fx_rates WHERE id = ?", (rate_id,))
            return cur.rowcount > 0

    def convert_cents_with_status(
        self,
        amount_cents: int,
        from_currency: str,
        to_currency: str,
        *,
        as_of_date: str | None = None,
        workspace_id: int = 1,
    ) -> tuple[int, int, bool]:
        """Convert minor units using symmetric integer rounding; returns `(converted_cents, used_rate_micros, found)`."""
        fc = (from_currency or "PHP").strip().upper()
        tc = (to_currency or "PHP").strip().upper()
        if fc == tc:
            return int(amount_cents), FX_SCALE, True

        eff = validate_iso_date(as_of_date) if as_of_date else date.today().isoformat()
        with self.db.transaction() as conn:
            direct = conn.execute(
                """
                SELECT rate_micros FROM ledger_fx_rates
                WHERE workspace_id = ? AND from_currency = ? AND to_currency = ? AND effective_date <= ?
                ORDER BY effective_date DESC LIMIT 1
                """,
                (workspace_id, fc, tc, eff),
            ).fetchone()
            if direct is None:
                direct = conn.execute(
                    """
                    SELECT rate_micros FROM ledger_fx_rates
                    WHERE workspace_id = ? AND from_currency = ? AND to_currency = ?
                    ORDER BY effective_date DESC LIMIT 1
                    """,
                    (workspace_id, fc, tc),
                ).fetchone()
            if direct is not None:
                m = int(direct["rate_micros"])
                converted = _round_div_half_up(int(amount_cents) * m, FX_SCALE)
                return int(converted), m, True

            inv = conn.execute(
                """
                SELECT rate_micros FROM ledger_fx_rates
                WHERE workspace_id = ? AND from_currency = ? AND to_currency = ? AND effective_date <= ?
                ORDER BY effective_date DESC LIMIT 1
                """,
                (workspace_id, tc, fc, eff),
            ).fetchone()
            if inv is None:
                inv = conn.execute(
                    """
                    SELECT rate_micros FROM ledger_fx_rates
                    WHERE workspace_id = ? AND from_currency = ? AND to_currency = ?
                    ORDER BY effective_date DESC LIMIT 1
                    """,
                    (workspace_id, tc, fc),
                ).fetchone()
            if inv is not None and int(inv["rate_micros"]) > 0:
                inv_m = int(inv["rate_micros"])
                converted = _round_div_half_up(int(amount_cents) * FX_SCALE, inv_m)
                eff_micros = _round_div_half_up(FX_SCALE * FX_SCALE, inv_m)
                return int(converted), int(eff_micros), True

        return int(amount_cents), FX_SCALE, False

    def convert_cents(
        self,
        amount_cents: int,
        from_currency: str,
        to_currency: str,
        *,
        as_of_date: str | None = None,
        workspace_id: int = 1,
    ) -> tuple[int, int]:
        """Convert minor units using integer `rate_micros`; returns `(converted_cents, used_rate_micros)`."""
        converted, used_m, _ = self.convert_cents_with_status(
            amount_cents,
            from_currency,
            to_currency,
            as_of_date=as_of_date,
            workspace_id=workspace_id,
        )
        return converted, used_m

    def consolidated_summary(
        self,
        *,
        workspace_id: int = 1,
        base_currency: str | None = None,
    ) -> dict[str, Any]:
        """Consolidate multi-currency entries (including split entries) into `base_currency`."""
        base = (base_currency or str(self.db.get_setting("currency", "PHP"))).strip().upper()
        entries = self.ledger.list_entries(workspace_id=workspace_id, include_reversed=True)

        income_base = 0
        expense_base = 0
        by_currency: dict[str, dict[str, int]] = {}
        unmapped: set[str] = set()

        for e in entries:
            curr = str(e.get("currency") or base).upper()
            edate = str(e["entry_date"])
            bucket = by_currency.setdefault(curr, {"income_cents": 0, "expense_cents": 0, "converted_net_cents": 0})

            if int(e.get("is_split", 0)) == 1 and e.get("splits"):
                for sp in e["splits"]:
                    stype = str(sp.get("account_type") or "")
                    signed = int(sp["signed_cents"])
                    if stype == "income":
                        raw_inc = -signed
                        conv, _, found = self.convert_cents_with_status(
                            raw_inc, curr, base, as_of_date=edate, workspace_id=workspace_id
                        )
                        if not found:
                            unmapped.add(curr)
                        income_base += conv
                        bucket["income_cents"] += raw_inc
                        bucket["converted_net_cents"] += conv
                    elif stype == "expense":
                        raw_exp = signed
                        conv, _, found = self.convert_cents_with_status(
                            raw_exp, curr, base, as_of_date=edate, workspace_id=workspace_id
                        )
                        if not found:
                            unmapped.add(curr)
                        expense_base += conv
                        bucket["expense_cents"] += raw_exp
                        bucket["converted_net_cents"] -= conv
                continue

            amt = int(e["amount_cents"])
            conv, _, found = self.convert_cents_with_status(
                amt, curr, base, as_of_date=edate, workspace_id=workspace_id
            )
            if not found:
                unmapped.add(curr)

            if e["kind"] == "income":
                income_base += conv
                bucket["income_cents"] += amt
                bucket["converted_net_cents"] += conv
            elif e["kind"] == "expense":
                expense_base += conv
                bucket["expense_cents"] += amt
                bucket["converted_net_cents"] -= conv

        return {
            "workspace_id": workspace_id,
            "base_currency": base,
            "total_income_base_cents": income_base,
            "total_expense_base_cents": expense_base,
            "net_base_cents": income_base - expense_base,
            "by_currency": by_currency,
            "unmapped_currencies": sorted(unmapped),
        }

    # ------------------------------------------------------------------
    # 2. Fiscal Period Close / Lock (`ledger_closed_periods`)
    # ------------------------------------------------------------------
    def list_closed_periods(self, *, workspace_id: int = 1) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM ledger_closed_periods WHERE workspace_id = ? ORDER BY lock_through_date DESC",
                (workspace_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def close_period(
        self,
        *,
        period_ym: str,
        notes: str = "",
        workspace_id: int = 1,
    ) -> dict[str, Any]:
        ym = period_ym.strip()
        lock_date = _last_day_of_ym(ym)
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ledger_closed_periods (workspace_id, period_ym, lock_through_date, notes, closed_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(workspace_id, period_ym) DO UPDATE SET
                    lock_through_date = excluded.lock_through_date,
                    notes = excluded.notes,
                    closed_at = excluded.closed_at
                """,
                (workspace_id, ym, lock_date, notes.strip(), now),
            )
            row = conn.execute(
                "SELECT * FROM ledger_closed_periods WHERE workspace_id = ? AND period_ym = ?",
                (workspace_id, ym),
            ).fetchone()
            return dict(row)

    def reopen_period(self, *, period_ym: str, workspace_id: int = 1) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM ledger_closed_periods WHERE workspace_id = ? AND period_ym = ?",
                (workspace_id, period_ym.strip()),
            )
            return cur.rowcount > 0

    def latest_lock_date(self, *, workspace_id: int = 1) -> str | None:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT MAX(lock_through_date) AS max_d FROM ledger_closed_periods WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchone()
            return str(row["max_d"]) if row and row["max_d"] else None

    # ------------------------------------------------------------------
    # 3. Cross-Suite Publishing (Juno Word Pro & Juno Slides Pro)
    # ------------------------------------------------------------------
    def publish_report_to_word(
        self,
        *,
        workspace_id: int = 1,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict[str, Any]:
        if self.documents is None:
            raise RuntimeError("DocumentsService is not configured for publishing.")

        currency = str(self.db.get_setting("currency", "PHP")).upper()
        pnl = self.reports.income_statement(workspace_id=workspace_id, date_from=date_from, date_to=date_to)
        bs = self.reports.balance_sheet(workspace_id=workspace_id, as_of_date=pnl["date_to"])
        cf = self.reports.cash_flow_statement(workspace_id=workspace_id, date_from=pnl["date_from"], date_to=pnl["date_to"])

        rev_rows = "".join(
            f"<tr><td>{html.escape(r['category'])}</td><td>{_fmt_money(r['amount_cents'], currency)}</td></tr>"
            for r in pnl["revenue"]
        ) or "<tr><td>No revenue recorded</td><td>0.00</td></tr>"

        exp_rows = "".join(
            f"<tr><td>{html.escape(e['category'])}</td><td>{_fmt_money(e['amount_cents'], currency)}</td></tr>"
            for e in pnl["expenses"]
        ) or "<tr><td>No expenses recorded</td><td>0.00</td></tr>"

        asset_rows = "".join(
            f"<tr><td>{html.escape(a['account'])}</td><td>{_fmt_money(a['balance_cents'], currency)}</td></tr>"
            for a in bs["assets"]
        ) or "<tr><td>No assets recorded</td><td>0.00</td></tr>"

        title = f"Financial Review ({pnl['date_from']} to {pnl['date_to']})"
        content_html = (
            f"<h1>{html.escape(title)}</h1>"
            f"<p><em>Generated offline by Juno Ledger · Currency: {html.escape(currency)} · "
            f"Balance Sheet Proof: {'BALANCED' if bs['balanced'] else 'CHECK'}</em></p>"
            "<h2>Executive Summary</h2>"
            "<table><thead><tr><th>Metric</th><th>Amount</th></tr></thead><tbody>"
            f"<tr><td>Total Revenue</td><td>{_fmt_money(pnl['total_income_cents'], currency)}</td></tr>"
            f"<tr><td>Total Expenses</td><td>{_fmt_money(pnl['total_expense_cents'], currency)}</td></tr>"
            f"<tr><td>Net Income ({pnl['savings_rate_pct']}% savings)</td><td>{_fmt_money(pnl['net_income_cents'], currency)}</td></tr>"
            f"<tr><td>Net Worth (As of {html.escape(bs['as_of_date'])})</td><td>{_fmt_money(bs['net_worth_cents'], currency)}</td></tr>"
            f"<tr><td>Ending Cash</td><td>{_fmt_money(cf['ending_cash_cents'], currency)}</td></tr>"
            "</tbody></table>"
            "<h2>Revenue Breakdown</h2>"
            f"<table><thead><tr><th>Category</th><th>Amount</th></tr></thead><tbody>{rev_rows}</tbody></table>"
            "<h2>Expense Breakdown</h2>"
            f"<table><thead><tr><th>Category</th><th>Amount</th></tr></thead><tbody>{exp_rows}</tbody></table>"
            "<h2>Assets &amp; Position</h2>"
            f"<table><thead><tr><th>Account</th><th>Balance</th></tr></thead><tbody>{asset_rows}</tbody></table>"
            "<blockquote>Prepared 100% offline from SQLite integer-exact accounting records. Ready for grammar review or .docx export.</blockquote>"
        )

        return self.documents.create_document(
            title=title,
            content_html=content_html,
            dialect="en-US",
            page_size="a4",
            margins="normal",
            orientation="portrait",
            paper_style="print_white",
            header_text="Juno Financial Review",
            footer_text=f"Generated {datetime.now().strftime('%Y-%m-%d')}",
            line_spacing="1.5",
        )

    def publish_report_to_slides(
        self,
        *,
        workspace_id: int = 1,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict[str, Any]:
        if self.decks is None:
            raise RuntimeError("DecksService is not configured for publishing.")

        currency = str(self.db.get_setting("currency", "PHP")).upper()
        pnl = self.reports.income_statement(workspace_id=workspace_id, date_from=date_from, date_to=date_to)
        bs = self.reports.balance_sheet(workspace_id=workspace_id, as_of_date=pnl["date_to"])
        fc = self.automation.cashflow_forecast(workspace_id=workspace_id, days=90)
        ym = pnl["date_to"][:7]
        buds = self.ledger.get_budget_progress(workspace_id=workspace_id, month_ym=ym)

        top_exp = pnl["expenses"][:5]
        chart_labels = [e["category"] for e in top_exp] or ["General"]
        chart_values = [round(e["amount_cents"] / 100.0, 2) for e in top_exp] or [0.0]

        bs_rows = [["Account", "Section", "Balance"]]
        for a in bs["assets"][:4]:
            bs_rows.append([a["account"], "Asset", _fmt_money(a["balance_cents"], currency)])
        for lb in bs["liabilities"][:2]:
            bs_rows.append([lb["account"], "Liability", _fmt_money(lb["balance_cents"], currency)])
        bs_rows.append(["Net Worth", "Total", _fmt_money(bs["net_worth_cents"], currency)])

        slides = [
            {
                "id": "fin_s1",
                "layout": "title",
                "heading": "Executive Financial Review",
                "subheading": f"{pnl['date_from']} to {pnl['date_to']} · Net Worth {_fmt_money(bs['net_worth_cents'], currency)}",
                "notes": f"Savings rate: {pnl['savings_rate_pct']}%. Balance sheet proof: {'Balanced' if bs['balanced'] else 'Check'}.",
                "transition": "fade",
            },
            {
                "id": "fin_s2",
                "layout": "blank",
                "heading": "Income & Expense Highlights",
                "transition": "slide",
                "notes": f"Total revenue {_fmt_money(pnl['total_income_cents'], currency)} vs expenses {_fmt_money(pnl['total_expense_cents'], currency)}.",
                "elements": [
                    {
                        "id": "el_h2",
                        "kind": "text",
                        "x": 6,
                        "y": 6,
                        "w": 88,
                        "h": 12,
                        "z": 1,
                        "text": "P&L Highlights",
                        "font_family": "Georgia",
                        "font_size": 32,
                        "bold": True,
                    },
                    {
                        "id": "el_c2",
                        "kind": "chart",
                        "x": 6,
                        "y": 22,
                        "w": 54,
                        "h": 66,
                        "z": 2,
                        "chart_type": "bar",
                        "title": f"Top Expenses ({currency})",
                        "labels": chart_labels,
                        "values": chart_values,
                        "color": "#FF7A3D",
                    },
                    {
                        "id": "el_t2",
                        "kind": "table",
                        "x": 63,
                        "y": 26,
                        "w": 31,
                        "h": 54,
                        "z": 3,
                        "rows": [
                            ["Metric", "Value"],
                            ["Revenue", _fmt_money(pnl["total_income_cents"], currency)],
                            ["Expenses", _fmt_money(pnl["total_expense_cents"], currency)],
                            ["Net", _fmt_money(pnl["net_income_cents"], currency)],
                            ["Savings", f"{pnl['savings_rate_pct']}%"],
                        ],
                        "header_row": True,
                        "accent_color": "#FF7A3D",
                    },
                ],
            },
            {
                "id": "fin_s3",
                "layout": "blank",
                "heading": "Balance Sheet & Net Worth",
                "transition": "slide",
                "notes": f"Total Assets {_fmt_money(bs['total_assets_cents'], currency)} == Liabilities + Equity.",
                "elements": [
                    {
                        "id": "el_h3",
                        "kind": "text",
                        "x": 6,
                        "y": 6,
                        "w": 88,
                        "h": 12,
                        "z": 1,
                        "text": "Balance Sheet & Net Worth",
                        "font_family": "Georgia",
                        "font_size": 32,
                        "bold": True,
                    },
                    {
                        "id": "el_tbl3",
                        "kind": "table",
                        "x": 6,
                        "y": 24,
                        "w": 88,
                        "h": 62,
                        "z": 2,
                        "rows": bs_rows,
                        "header_row": True,
                        "accent_color": "#10B981",
                    },
                ],
            },
            {
                "id": "fin_s4",
                "layout": "blank",
                "heading": "90-Day Cash-Flow Outlook",
                "transition": "zoom",
                "notes": f"Budgets spent: {_fmt_money(buds['total_spent_cents'], currency)} of {_fmt_money(buds['total_budget_cents'], currency)}.",
                "elements": [
                    {
                        "id": "el_h4",
                        "kind": "text",
                        "x": 6,
                        "y": 6,
                        "w": 88,
                        "h": 12,
                        "z": 1,
                        "text": "Budget & 90-Day Cash-Flow Outlook",
                        "font_family": "Georgia",
                        "font_size": 30,
                        "bold": True,
                    },
                    {
                        "id": "el_c4",
                        "kind": "chart",
                        "x": 6,
                        "y": 22,
                        "w": 88,
                        "h": 66,
                        "z": 2,
                        "chart_type": "line",
                        "title": f"Projected Cash Runway ({currency})",
                        "labels": ["Now", "Day 30", "Day 60", "Day 90"],
                        "values": [
                            round(fc["starting_cash_cents"] / 100.0, 2),
                            round(fc["day_30_cents"] / 100.0, 2),
                            round(fc["day_60_cents"] / 100.0, 2),
                            round(fc["day_90_cents"] / 100.0, 2),
                        ],
                        "color": "#38BDF8",
                    },
                ],
            },
        ]

        title = f"Financial Deck ({pnl['date_from']} to {pnl['date_to']})"
        return self.decks.create_deck(
            title=title,
            dialect="en-US",
            theme_preset="emerald_exec",
            slides=slides,
        )

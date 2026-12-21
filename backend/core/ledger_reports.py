r"""Deterministic, integer-exact Financial Statements for Juno Ledger (Phase 9).

Zero floating-point drift, zero AI dependency:
- Income Statement (P&L) with optional prior-period comparison & savings rate %
- Balance Sheet with explicit `Assets == Liabilities + Equity` verification
- Cash Flow Statement (Operating, Investing/Savings, Financing)
- Trial Balance with explicit `Debits == Credits` verification
- Monthly Trends time series for clean offline SVG visualization
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from typing import Any

from .ledger import LedgerService


def _month_end_iso(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    last_d = calendar.monthrange(y, m)[1]
    return f"{y:04d}-{m:02d}-{last_d:02d}"


def _parse_iso_date(val: str | None, fallback: date) -> date:
    if not val:
        return fallback
    try:
        return datetime.strptime(val.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return fallback


def _month_shift(ym: str, delta: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    total = (y * 12 + (m - 1)) + delta
    ny, nm = divmod(total, 12)
    return f"{ny:04d}-{nm + 1:02d}"


class LedgerReportsService:
    """Computes integer-exact accounting statements directly from SQLite via `LedgerService`."""

    def __init__(self, ledger: LedgerService) -> None:
        self.ledger = ledger

    def _account_types_and_openings(self, workspace_id: int) -> tuple[dict[str, str], dict[str, int]]:
        self.ledger.ensure_default_accounts(workspace_id)
        with self.ledger.db.transaction() as conn:
            rows = conn.execute(
                "SELECT name, account_type, opening_balance_cents FROM ledger_accounts WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchall()
        types: dict[str, str] = {}
        openings: dict[str, int] = {}
        for r in rows:
            name = str(r["name"])
            types[name] = str(r["account_type"])
            openings[name] = int(r["opening_balance_cents"])
        return types, openings

    def _entry_to_postings(
        self,
        entry: dict[str, Any],
        acct_types: dict[str, str],
    ) -> list[tuple[str, str, str, int]]:
        """Normalize any simple or split entry into balanced `(account_name, account_type, category, signed_cents)` legs.

        Convention: positive `signed_cents` = Debit, negative `signed_cents` = Credit.
        Every entry satisfies `SUM(signed_cents) == 0`.
        """
        if int(entry.get("is_split", 0)) == 1 and entry.get("splits"):
            return [
                (
                    str(sp["account_name"]),
                    str(sp["account_type"]),
                    str(sp["category"] or sp["account_name"]),
                    int(sp["signed_cents"]),
                )
                for sp in entry["splits"]
            ]

        amt = int(entry["amount_cents"])
        kind = str(entry["kind"])
        acct = str(entry["account"])
        counter = str(entry["counter_account"])
        cat = str(entry["category"] or "General")

        if kind == "income":
            inc_acct = counter or f"Income:{cat}"
            return [
                (acct, acct_types.get(acct, "asset"), acct, amt),
                (inc_acct, "income", cat, -amt),
            ]
        if kind == "expense":
            exp_acct = counter or f"Expense:{cat}"
            return [
                (exp_acct, "expense", cat, amt),
                (acct, acct_types.get(acct, "asset"), acct, -amt),
            ]
        if kind == "transfer":
            src = counter or "Cash"
            return [
                (acct, acct_types.get(acct, "asset"), cat, amt),
                (src, acct_types.get(src, "asset"), cat, -amt),
            ]
        return []

    def _period_pnl_totals(
        self,
        workspace_id: int,
        date_from: str,
        date_to: str,
    ) -> tuple[dict[str, int], dict[str, int], int, int]:
        acct_types, _ = self._account_types_and_openings(workspace_id)
        entries = self.ledger.query_entries(
            workspace_id=workspace_id,
            date_from=date_from,
            date_to=date_to,
            include_reversed=True,
            sort_by="entry_date",
            sort_dir="asc",
        )
        income_by_cat: dict[str, int] = {}
        expense_by_cat: dict[str, int] = {}
        for e in entries:
            for _, atype, cat, signed in self._entry_to_postings(e, acct_types):
                if atype == "income":
                    income_by_cat[cat] = income_by_cat.get(cat, 0) + (-signed)
                elif atype == "expense":
                    expense_by_cat[cat] = expense_by_cat.get(cat, 0) + signed
        income_by_cat = {k: v for k, v in income_by_cat.items() if v != 0}
        expense_by_cat = {k: v for k, v in expense_by_cat.items() if v != 0}
        return (
            income_by_cat,
            expense_by_cat,
            sum(income_by_cat.values()),
            sum(expense_by_cat.values()),
        )

    # ------------------------------------------------------------------
    # 1. Income Statement (P&L)
    # ------------------------------------------------------------------
    def income_statement(
        self,
        *,
        workspace_id: int = 1,
        date_from: str | None = None,
        date_to: str | None = None,
        compare_prev: bool = True,
    ) -> dict[str, Any]:
        today = date.today()
        d_to = _parse_iso_date(date_to, today)
        d_from = _parse_iso_date(date_from, d_to.replace(day=1))
        if d_from > d_to:
            d_from, d_to = d_to, d_from

        inc_map, exp_map, total_inc, total_exp = self._period_pnl_totals(
            workspace_id, d_from.isoformat(), d_to.isoformat()
        )
        net_inc = total_inc - total_exp
        savings_rate = round((net_inc / total_inc) * 100.0, 1) if total_inc > 0 else 0.0

        prev_block: dict[str, Any] | None = None
        if compare_prev:
            span_days = (d_to - d_from).days + 1
            prev_to = d_from - timedelta(days=1)
            prev_from = prev_to - timedelta(days=span_days - 1)
            _, _, p_inc, p_exp = self._period_pnl_totals(
                workspace_id, prev_from.isoformat(), prev_to.isoformat()
            )
            p_net = p_inc - p_exp
            prev_block = {
                "date_from": prev_from.isoformat(),
                "date_to": prev_to.isoformat(),
                "total_income_cents": p_inc,
                "total_expense_cents": p_exp,
                "net_income_cents": p_net,
                "income_delta_cents": total_inc - p_inc,
                "expense_delta_cents": total_exp - p_exp,
                "net_delta_cents": net_inc - p_net,
            }

        return {
            "workspace_id": workspace_id,
            "date_from": d_from.isoformat(),
            "date_to": d_to.isoformat(),
            "revenue": [
                {"category": k, "amount_cents": v}
                for k, v in sorted(inc_map.items(), key=lambda kv: -kv[1])
            ],
            "expenses": [
                {"category": k, "amount_cents": v}
                for k, v in sorted(exp_map.items(), key=lambda kv: -kv[1])
            ],
            "total_income_cents": total_inc,
            "total_expense_cents": total_exp,
            "net_income_cents": net_inc,
            "savings_rate_pct": savings_rate,
            "previous_period": prev_block,
        }

    # ------------------------------------------------------------------
    # 2. Balance Sheet (Assets == Liabilities + Equity)
    # ------------------------------------------------------------------
    def balance_sheet(
        self,
        *,
        workspace_id: int = 1,
        as_of_date: str | None = None,
    ) -> dict[str, Any]:
        as_of = _parse_iso_date(as_of_date, date.today()).isoformat()
        acct_types, openings = self._account_types_and_openings(workspace_id)
        entries = self.ledger.query_entries(
            workspace_id=workspace_id,
            date_to=as_of,
            include_reversed=True,
            sort_by="entry_date",
            sort_dir="asc",
        )

        # Opening balances create an equal offsetting credit in Opening Balances Equity
        balances: dict[str, int] = {}
        opening_equity_signed = 0
        for name, ob in openings.items():
            if ob != 0:
                balances[name] = ob
                atype = acct_types.get(name, "asset")
                if atype != "equity":
                    opening_equity_signed -= ob

        retained_earnings_cents = 0
        for e in entries:
            for aname, atype, _, signed in self._entry_to_postings(e, acct_types):
                if atype == "income":
                    retained_earnings_cents += -signed
                elif atype == "expense":
                    retained_earnings_cents -= signed
                else:
                    balances[aname] = balances.get(aname, 0) + signed
                    acct_types.setdefault(aname, atype)

        assets: list[dict[str, Any]] = []
        liabilities: list[dict[str, Any]] = []
        equity: list[dict[str, Any]] = []

        for name, signed_bal in sorted(balances.items()):
            if signed_bal == 0:
                continue
            atype = acct_types.get(name, "asset")
            if atype == "asset":
                assets.append({"account": name, "balance_cents": signed_bal})
            elif atype == "liability":
                liabilities.append({"account": name, "balance_cents": -signed_bal})
            elif atype == "equity":
                equity.append({"account": name, "balance_cents": -signed_bal})

        if opening_equity_signed != 0:
            equity.append({"account": "Opening Balances Equity", "balance_cents": -opening_equity_signed})
        if retained_earnings_cents != 0:
            equity.append({"account": "Retained Earnings", "balance_cents": retained_earnings_cents})

        total_assets = sum(a["balance_cents"] for a in assets)
        total_liabilities = sum(l["balance_cents"] for l in liabilities)
        total_equity = sum(q["balance_cents"] for q in equity)

        return {
            "workspace_id": workspace_id,
            "as_of_date": as_of,
            "assets": assets,
            "liabilities": liabilities,
            "equity": equity,
            "total_assets_cents": total_assets,
            "total_liabilities_cents": total_liabilities,
            "total_equity_cents": total_equity,
            "net_worth_cents": total_assets - total_liabilities,
            "balanced": total_assets == (total_liabilities + total_equity),
        }

    # ------------------------------------------------------------------
    # 3. Cash Flow Statement
    # ------------------------------------------------------------------
    def cash_flow_statement(
        self,
        *,
        workspace_id: int = 1,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict[str, Any]:
        today = date.today()
        d_to = _parse_iso_date(date_to, today)
        d_from = _parse_iso_date(date_from, d_to.replace(day=1))
        if d_from > d_to:
            d_from, d_to = d_to, d_from

        acct_types, openings = self._account_types_and_openings(workspace_id)
        all_entries = self.ledger.query_entries(
            workspace_id=workspace_id,
            date_to=d_to.isoformat(),
            include_reversed=True,
            sort_by="entry_date",
            sort_dir="asc",
        )

        # Opening liquid cash (sum of asset accounts strictly before d_from)
        opening_cash = sum(ob for name, ob in openings.items() if acct_types.get(name) == "asset")
        operating_in = 0
        operating_out = 0
        investing_net = 0
        financing_net = 0

        from_iso = d_from.isoformat()
        for e in all_entries:
            edate = str(e["entry_date"])
            postings = self._entry_to_postings(e, acct_types)
            asset_delta = sum(s for _, at, _, s in postings if at == "asset")

            if edate < from_iso:
                opening_cash += asset_delta
                continue

            has_income = any(at == "income" for _, at, _, _ in postings)
            has_expense = any(at == "expense" for _, at, _, _ in postings)
            has_liab = any(at == "liability" for _, at, _, _ in postings)
            kind = str(e["kind"])

            if has_income or has_expense:
                if asset_delta >= 0:
                    operating_in += asset_delta
                else:
                    operating_out += -asset_delta
            elif has_liab:
                financing_net += asset_delta
            elif kind == "transfer":
                investing_net += asset_delta

        operating_net = operating_in - operating_out
        net_change = operating_net + investing_net + financing_net
        ending_cash = opening_cash + net_change

        return {
            "workspace_id": workspace_id,
            "date_from": d_from.isoformat(),
            "date_to": d_to.isoformat(),
            "opening_cash_cents": opening_cash,
            "operating_inflows_cents": operating_in,
            "operating_outflows_cents": operating_out,
            "operating_net_cents": operating_net,
            "investing_net_cents": investing_net,
            "financing_net_cents": financing_net,
            "net_cash_change_cents": net_change,
            "ending_cash_cents": ending_cash,
        }

    # ------------------------------------------------------------------
    # 4. Trial Balance (Debits == Credits exact proof)
    # ------------------------------------------------------------------
    def trial_balance(
        self,
        *,
        workspace_id: int = 1,
        as_of_date: str | None = None,
    ) -> dict[str, Any]:
        as_of = _parse_iso_date(as_of_date, date.today()).isoformat()
        acct_types, openings = self._account_types_and_openings(workspace_id)
        entries = self.ledger.query_entries(
            workspace_id=workspace_id,
            date_to=as_of,
            include_reversed=True,
            sort_by="entry_date",
            sort_dir="asc",
        )

        signed_totals: dict[str, int] = {}
        opening_offset = 0
        for name, ob in openings.items():
            if ob != 0:
                signed_totals[name] = ob
                if acct_types.get(name, "asset") != "equity":
                    opening_offset -= ob
        if opening_offset != 0:
            signed_totals["Opening Balances Equity"] = signed_totals.get("Opening Balances Equity", 0) + opening_offset
            acct_types.setdefault("Opening Balances Equity", "equity")

        for e in entries:
            for aname, atype, _, signed in self._entry_to_postings(e, acct_types):
                signed_totals[aname] = signed_totals.get(aname, 0) + signed
                acct_types.setdefault(aname, atype)

        rows: list[dict[str, Any]] = []
        tot_dr = 0
        tot_cr = 0
        for name, val in sorted(signed_totals.items()):
            if val == 0:
                continue
            dr = val if val > 0 else 0
            cr = -val if val < 0 else 0
            tot_dr += dr
            tot_cr += cr
            rows.append(
                {
                    "account": name,
                    "account_type": acct_types.get(name, "asset"),
                    "debit_cents": dr,
                    "credit_cents": cr,
                }
            )

        return {
            "workspace_id": workspace_id,
            "as_of_date": as_of,
            "rows": rows,
            "total_debits_cents": tot_dr,
            "total_credits_cents": tot_cr,
            "balanced": tot_dr == tot_cr,
        }

    # ------------------------------------------------------------------
    # 5. Monthly Trends (6 or 12 months)
    # ------------------------------------------------------------------
    def monthly_trends(
        self,
        *,
        workspace_id: int = 1,
        months: int = 6,
    ) -> dict[str, Any]:
        count = max(3, min(24, int(months)))
        cur_ym = date.today().strftime("%Y-%m")
        yms = [_month_shift(cur_ym, -(count - 1 - i)) for i in range(count)]

        points: list[dict[str, Any]] = []
        for ym in yms:
            end_iso = _month_end_iso(ym)
            _, _, inc, exp = self._period_pnl_totals(workspace_id, f"{ym}-01", end_iso)
            bs = self.balance_sheet(workspace_id=workspace_id, as_of_date=end_iso)
            label = datetime.strptime(f"{ym}-01", "%Y-%m-%d").strftime("%b")
            points.append(
                {
                    "month_ym": ym,
                    "label": label,
                    "income_cents": inc,
                    "expense_cents": exp,
                    "net_cents": inc - exp,
                    "net_worth_cents": bs["net_worth_cents"],
                }
            )

        return {"workspace_id": workspace_id, "months": count, "points": points}

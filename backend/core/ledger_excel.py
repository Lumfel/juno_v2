r"""Live-Formula `.xlsx` Workbook & CSV Exporter for Juno Ledger (Phase 9).

Uses `XlsxWriter` (already installed in `G:\june\juno_v2\.venv`) to build a 5-sheet
Excel workbook with REAL Excel formulas (`=SUMIFS`, `=SUM`, `=IF`) so every KPI,
P&L line, Balance Sheet equation, Trial Balance check, and Budget variance recalculates
live if the user opens and edits it in Microsoft Excel.
"""

from __future__ import annotations

import calendar
import csv
import io
from datetime import date
from typing import Any

from .ledger import LedgerService
from .ledger_reports import LedgerReportsService

_FORMULA_START_CHARS = ("=", "+", "-", "@", "\t", "\r")


def _neutralize_spreadsheet_text(value: Any) -> str:
    """Neutralize CSV/spreadsheet formula injection on untrusted user strings."""
    s = "" if value is None else str(value)
    if not s:
        return s
    if s[0] in _FORMULA_START_CHARS or s.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + s
    return s


def _month_end_iso(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    return f"{y:04d}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def export_csv_bytes(ledger: LedgerService, *, workspace_id: int = 1) -> tuple[bytes, str]:
    entries = ledger.query_entries(
        workspace_id=workspace_id,
        include_reversed=True,
        sort_by="entry_date",
        sort_dir="desc",
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Date", "Kind", "Description", "Payee", "Category", "Account", "Counter Account", "Amount", "Status", "Tags"]
    )
    for e in entries:
        amt = int(e["amount_cents"]) / 100.0
        signed = -amt if e["kind"] == "expense" else amt
        writer.writerow(
            [
                _neutralize_spreadsheet_text(e["entry_date"]),
                _neutralize_spreadsheet_text(e["kind"]),
                _neutralize_spreadsheet_text(e["description"]),
                _neutralize_spreadsheet_text(e.get("payee", "")),
                _neutralize_spreadsheet_text(e["category"]),
                _neutralize_spreadsheet_text(e["account"]),
                _neutralize_spreadsheet_text(e.get("counter_account", "")),
                f"{signed:.2f}",
                _neutralize_spreadsheet_text(e.get("reconcile_status", "uncleared")),
                _neutralize_spreadsheet_text(e.get("tags", "")),
            ]
        )
    fname = f"juno_ledger_{date.today().isoformat()}.csv"
    return buf.getvalue().encode("utf-8-sig"), fname


def export_excel_workbook_bytes(
    ledger: LedgerService,
    reports: LedgerReportsService,
    *,
    workspace_id: int = 1,
    date_from: str | None = None,
    date_to: str | None = None,
) -> tuple[bytes, str]:
    """Generate a styled 5-sheet `.xlsx` workbook powered by live Excel `=SUMIFS` and `=SUM` formulas."""
    try:
        import xlsxwriter
    except ImportError as exc:
        raise RuntimeError("XlsxWriter is not installed in the local venv.") from exc

    today = date.today()
    ym = today.strftime("%Y-%m")
    pnl = reports.income_statement(workspace_id=workspace_id, date_from=date_from, date_to=date_to)
    bs = reports.balance_sheet(workspace_id=workspace_id, as_of_date=date_to or today.isoformat())
    tb = reports.trial_balance(workspace_id=workspace_id, as_of_date=date_to or today.isoformat())
    budgets = ledger.get_budget_progress(workspace_id=workspace_id, month_ym=ym)
    entries = ledger.query_entries(
        workspace_id=workspace_id,
        include_reversed=True,
        sort_by="entry_date",
        sort_dir="asc",
    )

    output = io.BytesIO()
    wb = xlsxwriter.Workbook(
        output,
        {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
    )

    # Clean Swiss Executive Styles
    f_title = wb.add_format({"bold": True, "font_size": 15, "font_color": "#0F172A"})
    f_sub = wb.add_format({"font_size": 10, "font_color": "#64748B"})
    f_head = wb.add_format(
        {"bold": True, "bg_color": "#0F172A", "font_color": "#FFFFFF", "border": 1, "border_color": "#CBD5E1"}
    )
    f_sec = wb.add_format({"bold": True, "bg_color": "#F1F5F9", "font_color": "#0F172A", "top": 1, "bottom": 1})
    f_money = wb.add_format({"num_format": "#,##0.00"})
    f_money_bold = wb.add_format({"bold": True, "num_format": "#,##0.00", "top": 1, "bottom": 6})
    f_pct = wb.add_format({"num_format": "0.0%"})
    f_ok = wb.add_format({"bold": True, "font_color": "#047857", "bg_color": "#ECFDF5"})

    # ------------------------------------------------------------------
    # Sheet 4 built first in data logic, but added in executive tab order!
    # ------------------------------------------------------------------
    ws_dash = wb.add_worksheet("Dashboard & P&L")
    ws_bs = wb.add_worksheet("Balance Sheet")
    ws_tb = wb.add_worksheet("Trial Balance")
    ws_txn = wb.add_worksheet("Transactions")
    ws_bud = wb.add_worksheet("Budgets")

    # ------------------------------------------------------------------
    # 4. Transactions Sheet (feeds live =SUMIFS on Dashboard & Budgets)
    # ------------------------------------------------------------------
    txn_headers = ["Date", "Kind", "Description", "Payee", "Category", "Account", "Amount", "Status", "Tags"]
    ws_txn.write_row(0, 0, txn_headers, f_head)
    ws_txn.freeze_panes(1, 0)
    txn_rows: list[tuple[str, str, str, str, str, str, float, str, str]] = []
    for e in entries:
        if int(e.get("is_split", 0)) == 1 and e.get("splits"):
            for sp in e["splits"]:
                stype = str(sp.get("account_type") or "")
                signed = int(sp["signed_cents"])
                if stype == "income":
                    txn_rows.append(
                        (
                            str(e["entry_date"]),
                            "income",
                            str(sp.get("memo") or e["description"]),
                            str(e.get("payee") or ""),
                            str(sp.get("category") or "Split"),
                            str(sp.get("account_name") or e["account"]),
                            round((-signed) / 100.0, 2),
                            str(e.get("reconcile_status") or "uncleared"),
                            str(e.get("tags") or ""),
                        )
                    )
                elif stype == "expense":
                    txn_rows.append(
                        (
                            str(e["entry_date"]),
                            "expense",
                            str(sp.get("memo") or e["description"]),
                            str(e.get("payee") or ""),
                            str(sp.get("category") or "Split"),
                            str(sp.get("account_name") or e["account"]),
                            round(signed / 100.0, 2),
                            str(e.get("reconcile_status") or "uncleared"),
                            str(e.get("tags") or ""),
                        )
                    )
        else:
            txn_rows.append(
                (
                    str(e["entry_date"]),
                    str(e["kind"]),
                    str(e["description"]),
                    str(e.get("payee") or ""),
                    str(e["category"]),
                    str(e["account"]),
                    round(int(e["amount_cents"]) / 100.0, 2),
                    str(e.get("reconcile_status") or "uncleared"),
                    str(e.get("tags") or ""),
                )
            )

    for r_idx, row_vals in enumerate(txn_rows, start=1):
        ws_txn.write_string(r_idx, 0, _neutralize_spreadsheet_text(row_vals[0]))
        ws_txn.write_string(r_idx, 1, _neutralize_spreadsheet_text(row_vals[1]))
        ws_txn.write_string(r_idx, 2, _neutralize_spreadsheet_text(row_vals[2]))
        ws_txn.write_string(r_idx, 3, _neutralize_spreadsheet_text(row_vals[3]))
        ws_txn.write_string(r_idx, 4, _neutralize_spreadsheet_text(row_vals[4]))
        ws_txn.write_string(r_idx, 5, _neutralize_spreadsheet_text(row_vals[5]))
        ws_txn.write_number(r_idx, 6, row_vals[6], f_money)
        ws_txn.write_string(r_idx, 7, _neutralize_spreadsheet_text(row_vals[7]))
        ws_txn.write_string(r_idx, 8, _neutralize_spreadsheet_text(row_vals[8]))

    last_txn_row = max(2, len(txn_rows) + 1)
    ws_txn.autofilter(0, 0, last_txn_row - 1, len(txn_headers) - 1)
    ws_txn.set_column(0, 0, 13)
    ws_txn.set_column(1, 1, 11)
    ws_txn.set_column(2, 2, 32)
    ws_txn.set_column(3, 5, 18)
    ws_txn.set_column(6, 6, 14)
    ws_txn.set_column(7, 8, 14)

    # ------------------------------------------------------------------
    # 1. Dashboard & P&L Sheet (Powered by live =SUMIFS & =SUM formulas!)
    # ------------------------------------------------------------------
    p_from = pnl["date_from"]
    p_to = pnl["date_to"]
    date_criteria = (
        f',Transactions!$A$2:$A${last_txn_row},">={p_from}"'
        f',Transactions!$A$2:$A${last_txn_row},"<={p_to}"'
    )
    ws_dash.write_string(0, 0, "Juno Ledger — Executive Dashboard & Income Statement", f_title)
    ws_dash.write_string(1, 0, f"Period: {p_from} to {p_to} · Live Excel Formulas", f_sub)

    ws_dash.write_row(3, 0, ["KPI Metric", "Amount"], f_head)
    ws_dash.write_string(4, 0, "Total Revenue")
    ws_dash.write_formula(4, 1, f'=SUMIFS(Transactions!$G$2:$G${last_txn_row},Transactions!$B$2:$B${last_txn_row},"income"{date_criteria})', f_money_bold)
    ws_dash.write_string(5, 0, "Total Expenses")
    ws_dash.write_formula(5, 1, f'=SUMIFS(Transactions!$G$2:$G${last_txn_row},Transactions!$B$2:$B${last_txn_row},"expense"{date_criteria})', f_money_bold)
    ws_dash.write_string(6, 0, "Net Income")
    ws_dash.write_formula(6, 1, "=B5-B6", f_money_bold)
    ws_dash.write_string(7, 0, "Savings Rate")
    ws_dash.write_formula(7, 1, "=IF(B5>0,B7/B5,0)", f_pct)

    row = 9
    ws_dash.write_row(row, 0, ["Revenue by Category", "Amount"], f_head)
    row += 1
    rev_start = row + 1
    rev_cats = [r["category"] for r in pnl["revenue"]] or ["Salary"]
    for cat in rev_cats:
        ws_dash.write_string(row, 0, _neutralize_spreadsheet_text(cat))
        ws_dash.write_formula(
            row,
            1,
            f'=SUMIFS(Transactions!$G$2:$G${last_txn_row},Transactions!$B$2:$B${last_txn_row},"income",Transactions!$E$2:$E${last_txn_row},A{row + 1}{date_criteria})',
            f_money,
        )
        row += 1
    ws_dash.write_string(row, 0, "Total Revenue", f_sec)
    ws_dash.write_formula(row, 1, f"=SUM(B{rev_start}:B{row})", f_money_bold)
    row += 2

    ws_dash.write_row(row, 0, ["Expenses by Category", "Amount"], f_head)
    row += 1
    exp_start = row + 1
    exp_cats = [e["category"] for e in pnl["expenses"]] or ["General"]
    for cat in exp_cats:
        ws_dash.write_string(row, 0, _neutralize_spreadsheet_text(cat))
        ws_dash.write_formula(
            row,
            1,
            f'=SUMIFS(Transactions!$G$2:$G${last_txn_row},Transactions!$B$2:$B${last_txn_row},"expense",Transactions!$E$2:$E${last_txn_row},A{row + 1}{date_criteria})',
            f_money,
        )
        row += 1
    ws_dash.write_string(row, 0, "Total Expenses", f_sec)
    ws_dash.write_formula(row, 1, f"=SUM(B{exp_start}:B{row})", f_money_bold)
    ws_dash.set_column(0, 0, 34)
    ws_dash.set_column(1, 1, 18)

    # ------------------------------------------------------------------
    # 2. Balance Sheet (with =SUM and Accounting Equation check)
    # ------------------------------------------------------------------
    ws_bs.write_string(0, 0, "Balance Sheet", f_title)
    ws_bs.write_string(1, 0, f"As of {bs['as_of_date']}", f_sub)
    r = 3
    ws_bs.write_row(r, 0, ["Assets", "Balance"], f_head)
    r += 1
    a_start = r + 1
    for a in bs["assets"] or [{"account": "Cash", "balance_cents": 0}]:
        ws_bs.write_string(r, 0, _neutralize_spreadsheet_text(a["account"]))
        ws_bs.write_number(r, 1, round(a["balance_cents"] / 100.0, 2), f_money)
        r += 1
    ws_bs.write_string(r, 0, "Total Assets", f_sec)
    ws_bs.write_formula(r, 1, f"=SUM(B{a_start}:B{r})", f_money_bold)
    tot_a_row = r + 1
    r += 2

    ws_bs.write_row(r, 0, ["Liabilities", "Balance"], f_head)
    r += 1
    l_start = r + 1
    for lb in bs["liabilities"] or [{"account": "Credit Card", "balance_cents": 0}]:
        ws_bs.write_string(r, 0, _neutralize_spreadsheet_text(lb["account"]))
        ws_bs.write_number(r, 1, round(lb["balance_cents"] / 100.0, 2), f_money)
        r += 1
    ws_bs.write_string(r, 0, "Total Liabilities", f_sec)
    ws_bs.write_formula(r, 1, f"=SUM(B{l_start}:B{r})", f_money_bold)
    tot_l_row = r + 1
    r += 2

    ws_bs.write_row(r, 0, ["Equity", "Balance"], f_head)
    r += 1
    e_start = r + 1
    for eq in bs["equity"] or [{"account": "Retained Earnings", "balance_cents": 0}]:
        ws_bs.write_string(r, 0, _neutralize_spreadsheet_text(eq["account"]))
        ws_bs.write_number(r, 1, round(eq["balance_cents"] / 100.0, 2), f_money)
        r += 1
    ws_bs.write_string(r, 0, "Total Equity", f_sec)
    ws_bs.write_formula(r, 1, f"=SUM(B{e_start}:B{r})", f_money_bold)
    tot_e_row = r + 1
    r += 2

    ws_bs.write_string(r, 0, "Accounting Equation Check", f_sec)
    ws_bs.write_formula(
        r,
        1,
        f'=IF(ABS(B{tot_a_row}-(B{tot_l_row}+B{tot_e_row}))<0.01,"BALANCED","CHECK")',
        f_ok,
    )
    ws_bs.set_column(0, 0, 32)
    ws_bs.set_column(1, 1, 18)

    # ------------------------------------------------------------------
    # 3. Trial Balance (Debits == Credits check formula)
    # ------------------------------------------------------------------
    ws_tb.write_string(0, 0, "Trial Balance", f_title)
    ws_tb.write_string(1, 0, f"As of {tb['as_of_date']}", f_sub)
    ws_tb.write_row(3, 0, ["Account", "Type", "Debit", "Credit"], f_head)
    tr = 4
    for row_item in tb["rows"] or [{"account": "Cash", "account_type": "asset", "debit_cents": 0, "credit_cents": 0}]:
        ws_tb.write_string(tr, 0, _neutralize_spreadsheet_text(row_item["account"]))
        ws_tb.write_string(tr, 1, _neutralize_spreadsheet_text(row_item["account_type"]))
        ws_tb.write_number(tr, 2, round(row_item["debit_cents"] / 100.0, 2), f_money)
        ws_tb.write_number(tr, 3, round(row_item["credit_cents"] / 100.0, 2), f_money)
        tr += 1
    ws_tb.write_string(tr, 0, "Totals", f_sec)
    ws_tb.write_string(tr, 1, "", f_sec)
    ws_tb.write_formula(tr, 2, f"=SUM(C5:C{tr})", f_money_bold)
    ws_tb.write_formula(tr, 3, f"=SUM(D5:D{tr})", f_money_bold)
    ws_tb.write_string(tr + 1, 0, "Proof")
    ws_tb.write_formula(tr + 1, 2, f'=IF(ABS(C{tr + 1}-D{tr + 1})<0.01,"BALANCED","CHECK")', f_ok)
    ws_tb.set_column(0, 0, 28)
    ws_tb.set_column(1, 1, 12)
    ws_tb.set_column(2, 3, 16)

    # ------------------------------------------------------------------
    # 5. Budgets Sheet (Live =SUMIFS Actual vs Budget for current month)
    # ------------------------------------------------------------------
    bud_from = f"{ym}-01"
    bud_to = _month_end_iso(ym)
    bud_date_criteria = (
        f',Transactions!$A$2:$A${last_txn_row},">={bud_from}"'
        f',Transactions!$A$2:$A${last_txn_row},"<={bud_to}"'
    )
    ws_bud.write_string(0, 0, f"Monthly Budgets ({ym})", f_title)
    ws_bud.write_row(2, 0, ["Category", "Budget", "Actual (Live)", "Remaining", "% Used"], f_head)
    br = 3
    for item in budgets["items"] or [{"category": "General", "effective_budget_cents": 0}]:
        ws_bud.write_string(br, 0, _neutralize_spreadsheet_text(item["category"]))
        ws_bud.write_number(br, 1, round(item["effective_budget_cents"] / 100.0, 2), f_money)
        ws_bud.write_formula(
            br,
            2,
            f'=SUMIFS(Transactions!$G$2:$G${last_txn_row},Transactions!$B$2:$B${last_txn_row},"expense",Transactions!$E$2:$E${last_txn_row},A{br + 1}{bud_date_criteria})',
            f_money,
        )
        ws_bud.write_formula(br, 3, f"=B{br + 1}-C{br + 1}", f_money)
        ws_bud.write_formula(br, 4, f"=IF(B{br + 1}>0,C{br + 1}/B{br + 1},0)", f_pct)
        br += 1
    ws_bud.set_column(0, 0, 26)
    ws_bud.set_column(1, 4, 16)

    wb.close()
    fname = f"juno_ledger_{today.isoformat()}.xlsx"
    return output.getvalue(), fname

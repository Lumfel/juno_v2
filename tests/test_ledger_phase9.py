"""Unit & FastAPI integration tests for Ledger Phase 9 (Statements, Rules, Import, Recurring, Forecast, Live-Formula Excel)."""

import io
import zipfile
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app


def test_phase9_financial_statements_equations_and_trends(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "phase9_reports.db",
        music_dir=tmp_path / "music",
        receipts_dir=tmp_path / "receipts",
    )
    client = TestClient(app)

    today = date.today().isoformat()
    # Record income, expense, and a balanced split entry
    r1 = client.post(
        "/api/ledger/entries",
        json={
            "kind": "income",
            "amount_cents": 500_000,  # 5,000.00
            "description": "Monthly Salary",
            "category": "Salary",
            "account": "Bank",
            "entry_date": today,
        },
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/api/ledger/entries",
        json={
            "kind": "expense",
            "amount_cents": 120_000,  # 1,200.00
            "description": "Apartment Rent",
            "category": "Housing",
            "account": "Bank",
            "entry_date": today,
        },
    )
    assert r2.status_code == 201

    r3 = client.post(
        "/api/ledger/entries/split",
        json={
            "description": "Market & Coffee",
            "entry_date": today,
            "kind": "expense",
            "splits": [
                {"account_name": "Bank", "account_type": "asset", "category": "Bank", "signed_cents": -30_000},
                {"account_name": "Expense:Groceries", "account_type": "expense", "category": "Food & Groceries", "signed_cents": 20_000},
                {"account_name": "Expense:Dining", "account_type": "expense", "category": "Dining", "signed_cents": 10_000},
            ],
        },
    )
    assert r3.status_code == 201

    # 1. Income Statement (P&L)
    pnl = client.get("/api/ledger/reports/income-statement").json()
    assert pnl["total_income_cents"] == 500_000
    assert pnl["total_expense_cents"] == 150_000
    assert pnl["net_income_cents"] == 350_000
    assert pnl["savings_rate_pct"] == 70.0

    # 2. Balance Sheet (Assets == Liabilities + Equity)
    bs = client.get("/api/ledger/reports/balance-sheet").json()
    assert bs["balanced"] is True
    assert bs["total_assets_cents"] == 350_000
    assert bs["total_assets_cents"] == bs["total_liabilities_cents"] + bs["total_equity_cents"]

    # 3. Cash Flow Statement
    cf = client.get("/api/ledger/reports/cash-flow").json()
    assert cf["opening_cash_cents"] == 0
    assert cf["operating_inflows_cents"] == 500_000
    assert cf["operating_outflows_cents"] == 150_000
    assert cf["ending_cash_cents"] == 350_000

    # 4. Trial Balance (Debits == Credits)
    tb = client.get("/api/ledger/reports/trial-balance").json()
    assert tb["balanced"] is True
    assert tb["total_debits_cents"] == tb["total_credits_cents"]
    assert tb["total_debits_cents"] > 0

    # 5. Monthly Trends
    trends = client.get("/api/ledger/reports/trends?months=6").json()
    assert len(trends["points"]) == 6
    assert trends["points"][-1]["income_cents"] == 500_000


def test_phase9_rules_dedup_bank_import_recurring_forecast_and_live_excel(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "phase9_auto.db",
        music_dir=tmp_path / "music",
        receipts_dir=tmp_path / "receipts",
    )
    client = TestClient(app)

    # 1. Auto-categorization rule (0 AI)
    r_rule = client.post(
        "/api/ledger/rules",
        json={
            "name": "Coffee Rule",
            "pattern": "Starbucks",
            "match_field": "description",
            "match_type": "contains",
            "set_category": "Dining",
            "set_tags": "coffee",
        },
    )
    assert r_rule.status_code == 201

    # 2. Duplicate-safe CSV Bank Statement Import (double import must skip 100% duplicates)
    csv_body = (
        "Date,Description,Amount\n"
        "2026-12-01,Client Deposit,4000.00\n"
        "2026-12-02,Starbucks Reserve,-250.50\n"
    ).encode("utf-8")

    r_prev1 = client.post(
        "/api/ledger/import/preview",
        files={"file": ("bank_dec.csv", csv_body, "text/csv")},
        data={"workspace_id": "1", "default_account": "Bank"},
    )
    assert r_prev1.status_code == 200
    prev1 = r_prev1.json()
    assert prev1["total_rows"] == 2
    assert prev1["new_rows"] == 2
    assert prev1["duplicate_rows"] == 0
    # Verify rule matched Starbucks automatically
    sbux = next(r for r in prev1["rows"] if "Starbucks" in r["description"])
    assert sbux["category"] == "Dining"
    assert sbux["tags"] == "coffee"

    r_com1 = client.post(
        "/api/ledger/import/commit",
        json={"workspace_id": 1, "source_filename": "bank_dec.csv", "rows": prev1["rows"]},
    )
    assert r_com1.status_code == 201
    assert r_com1.json()["imported_count"] == 2

    # Second preview of identical CSV must mark every row as duplicate
    r_prev2 = client.post(
        "/api/ledger/import/preview",
        files={"file": ("bank_dec.csv", csv_body, "text/csv")},
        data={"workspace_id": "1", "default_account": "Bank"},
    )
    assert r_prev2.status_code == 200
    prev2 = r_prev2.json()
    assert prev2["new_rows"] == 0
    assert prev2["duplicate_rows"] == 2

    r_com2 = client.post(
        "/api/ledger/import/commit",
        json={"workspace_id": 1, "source_filename": "bank_dec.csv", "rows": prev2["rows"]},
    )
    assert r_com2.status_code == 201
    assert r_com2.json()["imported_count"] == 0
    assert r_com2.json()["skipped_duplicates"] == 2

    # 3. Recurring bill + reminder sync + Post Due + 90-day Forecast + What-If delta
    today = date.today()
    r_rec = client.post(
        "/api/ledger/recurring",
        json={
            "title": "Fiber Internet",
            "kind": "expense",
            "amount_cents": 150_000,
            "category": "Utilities",
            "account": "Bank",
            "frequency": "monthly",
            "next_due_date": today.isoformat(),
            "auto_remind": True,
        },
    )
    assert r_rec.status_code == 201

    # Verify auto_remind synced into Juno reminders table
    r_rems = client.get("/api/reminders").json()["reminders"]
    assert any("Fiber Internet" in rem["title"] for rem in r_rems)

    # Post Due Now
    r_post = client.post("/api/ledger/recurring/post-due", json={"workspace_id": 1})
    assert r_post.status_code == 200
    assert r_post.json()["posted_count"] == 1

    # Forecast 90 days (base vs What-If +1000/mo income)
    fc_base = client.get("/api/ledger/forecast?days=90").json()
    fc_whatif = client.get("/api/ledger/forecast?days=90&monthly_income_delta_cents=100000").json()
    assert fc_whatif["day_90_cents"] == fc_base["day_90_cents"] + 300_000

    # 4. Live-Formula Excel (.xlsx) Export + CSV Export
    r_xlsx = client.get("/api/ledger/export/xlsx?workspace_id=1")
    assert r_xlsx.status_code == 200
    assert "spreadsheetml.sheet" in r_xlsx.headers["content-type"]
    assert r_xlsx.content[:2] == b"PK"

    # Inspect raw OOXML sheets inside the zip to prove REAL live Excel formulas exist!
    with zipfile.ZipFile(io.BytesIO(r_xlsx.content)) as zf:
        xml_blob = "\n".join(
            zf.read(name).decode("utf-8", errors="ignore")
            for name in zf.namelist()
            if name.startswith("xl/worksheets/sheet")
        )
    assert "SUMIFS(" in xml_blob
    assert "SUM(" in xml_blob
    assert "BALANCED" in xml_blob

    # CSV export
    r_csv = client.get("/api/ledger/export/csv?workspace_id=1")
    assert r_csv.status_code == 200
    assert "Starbucks Reserve" in r_csv.text

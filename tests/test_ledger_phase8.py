"""Unit & FastAPI integration tests for Phase 8 Ledger Advancement I.

Covers:
- Typed Chart of Accounts (Asset/Liability/Equity/Income/Expense) + opening balances + Net Worth
- Balanced Double-Entry Split transactions (`SUM(signed_cents) == 0` invariant, atomic reversal, Undo)
- FTS5 search, multi-filter querying, and chronological running balances
- Bank Statement Reconciliation (`uncleared` -> `cleared` -> `reconciled`, exact 0 discrepancy enforcement)
- Monthly Category Budgets with rollover & overspend tracking
- File-backed Receipt Vault (`receipts/` on disk, static `/receipts/` serving, invalid type rejection)
"""

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.api import create_app
from backend.core import JunoDatabase, LedgerService, UndoManager


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (120, 180), color=(240, 240, 245)).save(buf, format="PNG")
    return buf.getvalue()


def test_chart_of_accounts_net_worth_and_balanced_splits(tmp_path: Path):
    db = JunoDatabase(tmp_path / "p8_splits.db")
    undo = UndoManager(db)
    ledger = LedgerService(db, undo, receipts_dir=tmp_path / "receipts")

    accts = ledger.list_accounts()
    assert any(a["name"] == "Cash" and a["account_type"] == "asset" for a in accts)
    assert any(a["name"] == "Credit Card" and a["account_type"] == "liability" for a in accts)

    # Custom bank account with opening balance + credit card liability
    bdo = ledger.create_account(
        name="BDO Checking",
        account_type="asset",
        code="1015",
        opening_balance_cents=1000000,  # 10,000.00
    )
    assert bdo["balance_cents"] == 1000000

    # Unbalanced split MUST be rejected
    with pytest.raises(ValueError, match="unbalanced"):
        ledger.record_split_entry(
            description="Bad split",
            splits=[
                {"account_name": "Cash", "signed_cents": -50000},
                {"account_name": "Expense:Groceries", "signed_cents": 40000},
            ],
        )

    # Valid 3-way split paycheck: Bank +42,000, Tax +5,000, Health +3,000, Income:Salary -50,000 (sum == 0)
    pay = ledger.record_split_entry(
        description="Monthly Paycheck Split",
        payee="Acme Corp",
        kind="income",
        entry_date="2026-12-01",
        splits=[
            {"account_name": "BDO Checking", "account_type": "asset", "category": "Salary", "signed_cents": 4200000},
            {"account_name": "Expense:Taxes", "account_type": "expense", "category": "Taxes", "signed_cents": 500000},
            {"account_name": "Expense:Health", "account_type": "expense", "category": "Health", "signed_cents": 300000},
            {"account_name": "Income:Salary", "account_type": "income", "category": "Salary", "signed_cents": -5000000},
        ],
    )
    assert pay["is_split"] == 1
    assert len(pay["splits"]) == 4

    summary = ledger.summarize()
    assert summary["total_income_cents"] == 5000000
    assert summary["total_expense_cents"] == 800000
    assert summary["net_cents"] == 4200000
    assert summary["account_balances_cents"]["BDO Checking"] == 5200000  # 10k opening + 42k net
    assert summary["assets_cents"] == 5200000
    assert summary["net_worth_cents"] == 5200000

    # Reversing split entry cancels all split legs cleanly
    rev = ledger.reverse_entry(pay["id"], reason="Wrong month")
    assert rev["is_split"] == 1
    after_rev = ledger.summarize()
    assert after_rev["total_income_cents"] == 0
    assert after_rev["total_expense_cents"] == 0
    assert after_rev["account_balances_cents"]["BDO Checking"] == 1000000

    # Undo reversal restores the split cleanly
    undo.undo_last()
    assert ledger.summarize()["total_income_cents"] == 5000000


def test_reconciliation_fts5_query_running_balance_and_budget_rollover(tmp_path: Path):
    db = JunoDatabase(tmp_path / "p8_rec_bud.db")
    ledger = LedgerService(db, receipts_dir=tmp_path / "receipts")

    # Opening balance on Bank = 5,000.00
    bank = next(a for a in ledger.list_accounts() if a["name"] == "Bank")
    ledger.update_account(bank["id"], opening_balance_cents=500000)

    # Prior month (2026-11) budget 3000.00, spent 2000.00 -> +1000.00 rollover into 2026-12
    ledger.upsert_budget(month_ym="2026-11", category="Food & Groceries", budget_cents=300000, rollover=False)
    e_nov = ledger.record_entry(
        kind="expense",
        amount_cents=200000,
        description="November Supermarket",
        payee="Puregold",
        category="Food & Groceries",
        account="Bank",
        entry_date="2026-11-15",
        tags="groceries,monthly",
    )

    # December (2026-12) budget 3000.00 with rollover -> effective budget 4000.00
    ledger.upsert_budget(month_ym="2026-12", category="Food & Groceries", budget_cents=300000, rollover=True)
    e_dec = ledger.record_entry(
        kind="expense",
        amount_cents=150000,
        description="December Produce Run",
        payee="Local Market",
        category="Food & Groceries",
        account="Bank",
        entry_date="2026-12-10",
        tags="groceries,fresh",
    )

    bud = ledger.get_budget_progress(month_ym="2026-12")
    assert len(bud["items"]) == 1
    item = bud["items"][0]
    assert item["rollover_cents"] == 100000
    assert item["effective_budget_cents"] == 400000
    assert item["spent_cents"] == 150000
    assert item["remaining_cents"] == 250000
    assert item["overspent"] is False

    # FTS5 query + running balance on Bank
    q_res = ledger.query_entries(q="Supermarket", account="Bank")
    assert len(q_res) == 1 and q_res[0]["id"] == e_nov["id"]

    reg = ledger.query_entries(account="Bank", sort_by="entry_date", sort_dir="asc")
    assert reg[0]["running_balance_cents"] == 300000  # 5000 - 2000
    assert reg[1]["running_balance_cents"] == 150000  # 3000 - 1500

    # Mark both cleared and reconcile to exact 1500.00 ending statement balance
    ledger.set_reconcile_status(e_nov["id"], "cleared")
    ledger.set_reconcile_status(e_dec["id"], "cleared")

    with pytest.raises(ValueError, match="discrepancy"):
        ledger.reconcile_account(
            account_name="Bank",
            statement_date="2026-12-31",
            statement_balance_cents=999999,
        )

    rec = ledger.reconcile_account(
        account_name="Bank",
        statement_date="2026-12-31",
        statement_balance_cents=150000,
    )
    assert rec["discrepancy_cents"] == 0
    assert rec["entry_count"] == 2
    assert ledger.get_entry(e_nov["id"])["reconcile_status"] == "reconciled"
    assert ledger.get_entry(e_dec["id"])["reconcile_status"] == "reconciled"


def test_phase8_fastapi_endpoints_and_receipt_vault(tmp_path: Path):
    receipts_dir = tmp_path / "receipts"
    app = create_app(
        mode="web",
        db_path=tmp_path / "p8_api.db",
        music_dir=tmp_path / "music",
        receipts_dir=receipts_dir,
    )
    client = TestClient(app)

    # CoA list & create
    r_accts = client.get("/api/ledger/accounts")
    assert r_accts.status_code == 200
    assert len(r_accts.json()["accounts"]) >= 10

    r_new_acct = client.post(
        "/api/ledger/accounts",
        json={"name": "GCash Wallet", "account_type": "asset", "code": "1025", "opening_balance_cents": 250000},
    )
    assert r_new_acct.status_code == 201

    # Balanced split via HTTP
    r_split = client.post(
        "/api/ledger/entries/split",
        json={
            "description": "Cafe & Groceries",
            "payee": "Town Plaza",
            "kind": "expense",
            "splits": [
                {"account_name": "GCash Wallet", "signed_cents": -45000},
                {"account_name": "Expense:Groceries", "category": "Food & Groceries", "signed_cents": 30000},
                {"account_name": "Expense:Dining", "category": "Dining", "signed_cents": 15000},
            ],
        },
    )
    assert r_split.status_code == 201
    entry_id = r_split.json()["entry"]["id"]

    # Attach PNG receipt -> stored on disk & served via static /receipts/{filename}
    r_rec = client.post(
        f"/api/ledger/entries/{entry_id}/receipt",
        files={"file": ("cafe_receipt.png", _png_bytes(), "image/png")},
    )
    assert r_rec.status_code == 200
    receipt_url = r_rec.json()["entry"]["receipt_url"]
    assert receipt_url.startswith("/receipts/receipt_")
    assert (receipts_dir / r_rec.json()["entry"]["receipt_filename"]).is_file()

    r_static = client.get(receipt_url)
    assert r_static.status_code == 200
    assert r_static.content[:4] == b"\x89PNG"

    # Reject disallowed receipt file extension
    r_bad = client.post(
        f"/api/ledger/entries/{entry_id}/receipt",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert r_bad.status_code == 400

    # Remove receipt cleans up disk file
    old_fname = r_rec.json()["entry"]["receipt_filename"]
    r_del_rec = client.delete(f"/api/ledger/entries/{entry_id}/receipt")
    assert r_del_rec.status_code == 200
    assert not (receipts_dir / old_fname).exists()

    # Budget upsert + query
    r_bud = client.post(
        "/api/ledger/budgets",
        json={"month_ym": "2026-12", "category": "Dining", "budget_cents": 100000, "rollover": True},
    )
    assert r_bud.status_code == 201
    r_bud_get = client.get("/api/ledger/budgets?month_ym=2026-12")
    assert r_bud_get.status_code == 200
    assert len(r_bud_get.json()["items"]) == 1

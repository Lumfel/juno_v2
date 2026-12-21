"""Unit & FastAPI integration tests for Ledger Phase 10 (Multi-Currency FX, Period Lock, Word/Slides Publishing & AI Bookkeeper)."""

import io
from pathlib import Path

from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from pptx import Presentation

from backend.api import create_app
from backend.core import JunoDatabase, LedgerService, UndoManager, classify_intent
from backend.core.ollama import LEDGER_TOOLS, ToolExecutor


def test_phase10_fx_period_lock_and_cross_suite_publishing(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "phase10.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
        receipts_dir=tmp_path / "receipts",
    )
    client = TestClient(app)

    # 1. Offline integer-scaled Multi-Currency FX (1 USD = 56.50 PHP)
    r_fx = client.post(
        "/api/ledger/fx",
        json={
            "workspace_id": 1,
            "from_currency": "USD",
            "to_currency": "PHP",
            "rate": 56.50,
            "effective_date": "2026-12-01",
        },
    )
    assert r_fx.status_code == 201
    assert r_fx.json()["rate"]["rate_micros"] == 56_500_000

    # Record $100.00 USD freelance income + PHP 1,000.00 local income + PHP 500.00 expense
    assert (
        client.post(
            "/api/ledger/entries",
            json={
                "kind": "income",
                "amount_cents": 10_000,  # $100.00 USD
                "currency": "USD",
                "description": "US Design Retainer",
                "category": "Freelance",
                "account": "Bank",
                "entry_date": "2026-12-05",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/ledger/entries",
            json={
                "kind": "income",
                "amount_cents": 100_000,  # PHP 1,000.00
                "currency": "PHP",
                "description": "Local Consulting",
                "category": "Freelance",
                "account": "Bank",
                "entry_date": "2026-12-06",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/ledger/entries",
            json={
                "kind": "expense",
                "amount_cents": 50_000,  # PHP 500.00
                "currency": "PHP",
                "description": "Groceries",
                "category": "Food & Groceries",
                "account": "Cash",
                "entry_date": "2026-12-07",
            },
        ).status_code
        == 201
    )

    cons = client.get("/api/ledger/fx/consolidated?base_currency=PHP").json()
    # $100 * 56.50 = PHP 5,650.00 (565,000 cents) + PHP 1,000.00 (100,000 cents) = 665,000 cents
    assert cons["total_income_base_cents"] == 665_000
    assert cons["total_expense_base_cents"] == 50_000
    assert cons["net_base_cents"] == 615_000
    assert cons["unmapped_currencies"] == []

    # 2. Fiscal Period Close Lock (`2026-11` -> blocks <= 2026-11-30, allows >= 2026-12-01)
    r_close = client.post(
        "/api/ledger/periods/close",
        json={"workspace_id": 1, "period_ym": "2026-11", "notes": "November finalized"},
    )
    assert r_close.status_code == 201
    assert r_close.json()["period"]["lock_through_date"] == "2026-11-30"

    r_blocked = client.post(
        "/api/ledger/entries",
        json={
            "kind": "expense",
            "amount_cents": 5_000,
            "description": "Backdated attempt",
            "category": "General",
            "account": "Cash",
            "entry_date": "2026-11-15",
        },
    )
    assert r_blocked.status_code == 400
    assert "closed" in r_blocked.text.lower()

    # Open period still accepts entries
    r_open = client.post(
        "/api/ledger/entries",
        json={
            "kind": "expense",
            "amount_cents": 5_000,
            "description": "Open period coffee",
            "category": "Dining",
            "account": "Cash",
            "entry_date": "2026-12-10",
        },
    )
    assert r_open.status_code == 201

    # Reopening period allows backdated entry again
    assert client.delete("/api/ledger/periods/2026-11").status_code == 200
    assert (
        client.post(
            "/api/ledger/entries",
            json={
                "kind": "expense",
                "amount_cents": 5_000,
                "description": "Now unlocked",
                "category": "General",
                "account": "Cash",
                "entry_date": "2026-11-15",
            },
        ).status_code
        == 201
    )

    # 3. Cross-Suite Publishing: Publish to Juno Word Pro -> verify valid .docx export
    r_word = client.post(
        "/api/ledger/publish/word",
        json={"workspace_id": 1, "date_from": "2026-12-01", "date_to": "2026-12-31"},
    )
    assert r_word.status_code == 201
    doc_id = r_word.json()["document"]["id"]
    r_docx = client.get(f"/api/documents/{doc_id}/export?format=docx")
    assert r_docx.status_code == 200
    parsed_doc = DocxDocument(io.BytesIO(r_docx.content))
    assert len(parsed_doc.tables) >= 3

    # 4. Cross-Suite Publishing: Publish to Juno Slides Pro -> verify valid 4-slide .pptx export
    r_slides = client.post(
        "/api/ledger/publish/slides",
        json={"workspace_id": 1, "date_from": "2026-12-01", "date_to": "2026-12-31"},
    )
    assert r_slides.status_code == 201
    deck = r_slides.json()["deck"]
    assert deck["slide_count"] == 4
    r_pptx = client.get(f"/api/decks/{deck['id']}/export")
    assert r_pptx.status_code == 200
    prs = Presentation(io.BytesIO(r_pptx.content))
    assert len(prs.slides) == 4
    assert any(sh.has_chart for sh in prs.slides[1].shapes)
    assert any(sh.has_table for sh in prs.slides[2].shapes)
    assert any(sh.has_chart for sh in prs.slides[3].shapes)


def test_phase10_bookkeeper_tools_limit_and_forecast_execution(tmp_path: Path):
    # Strictly <= 5 tools for qwen3:4b accuracy per rules.md
    assert len(LEDGER_TOOLS) == 5
    tool_names = [t["function"]["name"] for t in LEDGER_TOOLS]
    assert "get_cashflow_forecast" in tool_names

    assert classify_intent("How much will I have in 60 days? Check my cashflow forecast") == "ledger"
    assert classify_intent("Am I over budget on dining?") == "ledger"

    db = JunoDatabase(tmp_path / "tools10.db")
    undo = UndoManager(db)
    ledger = LedgerService(db, undo)
    executor = ToolExecutor(db, ledger, undo)

    r_rec = executor.execute(
        "record_ledger_entry",
        {"kind": "income", "amount": 2500.0, "description": "Paycheck", "account": "Bank", "payee": "Acme"},
    )
    assert r_rec["ok"] is True
    assert r_rec["undo_id"] is not None

    r_fc = executor.execute("get_cashflow_forecast", {"days": 60})
    assert r_fc["ok"] is True
    assert r_fc["forecast"]["starting_cash_cents"] == 250_000
    assert r_fc["forecast"]["day_60_cents"] == 250_000

"""Unit tests for backend.core.ledger (reversible accounting ledger & 1-click Undo stack)."""

from pathlib import Path
import pytest

from backend.core.db import JunoDatabase
from backend.core.ledger import LedgerService, UndoManager


def test_ledger_record_summary_and_reversal(tmp_path: Path):
    db = JunoDatabase(tmp_path / "ledger.db")
    undo = UndoManager(db)
    ledger = LedgerService(db, undo)

    inc = ledger.record_entry(
        kind="income",
        amount_cents=500000,
        description="Monthly paycheck",
        template_key="salary",
    )
    exp = ledger.record_entry(
        kind="expense",
        amount_cents=125050,
        description="Weekly market run",
        template_key="groceries",
    )

    summary = ledger.summarize()
    assert summary["total_income_cents"] == 500000
    assert summary["total_expense_cents"] == 125050
    assert summary["net_cents"] == 374950
    assert summary["account_balances_cents"]["Bank"] == 500000
    assert summary["account_balances_cents"]["Cash"] == -125050

    # Reverse the expense entry
    rev = ledger.reverse_entry(exp["id"], reason="Duplicate entry")
    assert rev["reverses_id"] == exp["id"]
    assert rev["amount_cents"] == -125050

    orig_after = ledger.get_entry(exp["id"])
    assert orig_after is not None
    assert orig_after["voided"] == 1
    assert orig_after["reversed_by_id"] == rev["id"]

    # Totals net out cleanly after reversal
    after_summary = ledger.summarize()
    assert after_summary["total_expense_cents"] == 0
    assert after_summary["net_cents"] == 500000
    assert after_summary["account_balances_cents"]["Cash"] == 0

    # Double reversal is blocked
    with pytest.raises(ValueError, match="already been reversed"):
        ledger.reverse_entry(exp["id"])

    # Cannot reverse a reversal entry itself
    with pytest.raises(ValueError, match="already a reversal"):
        ledger.reverse_entry(rev["id"])

    # Undo the reversal -> original expense becomes active again and reversal row is removed
    undone = undo.undo_last()
    assert undone is not None
    assert undone["action"] == "reverse"
    assert ledger.get_entry(rev["id"]) is None
    restored_orig = ledger.get_entry(exp["id"])
    assert restored_orig is not None and restored_orig["voided"] == 0
    assert ledger.summarize()["total_expense_cents"] == 125050

    # Original income remains intact
    assert ledger.get_entry(inc["id"]) is not None


def test_undo_stack_restores_task_and_settings(tmp_path: Path):
    db = JunoDatabase(tmp_path / "undo.db")
    undo = UndoManager(db)

    # Task create -> undo deletes task
    task = db.create_task("Prepare slides", start_date="2026-12-18", days=2)
    undo.record(
        action="create",
        entity_type="task",
        entity_id=task["id"],
        summary="Created task",
        before=None,
        after=task,
    )
    res = undo.undo_last()
    assert res is not None and res["restored"] is True
    assert db.get_task(task["id"]) is None

    # Setting update -> undo restores previous theme
    prev_theme = db.get_setting("theme")
    db.set_setting("theme", "cherry")
    undo.record(
        action="update",
        entity_type="setting",
        entity_id="theme",
        summary="Theme -> cherry",
        before={"existed": True, "value": prev_theme},
        after={"value": "cherry"},
    )
    assert db.get_setting("theme") == "cherry"
    undo.undo_last()
    assert db.get_setting("theme") == "paul"

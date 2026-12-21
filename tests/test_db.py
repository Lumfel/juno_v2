"""Unit tests for backend.core.db (SQLite WAL, FTS5, migrations, and CRUD)."""

from pathlib import Path

from backend.core.db import DEFAULT_DB_PATH, JunoDatabase


def test_default_db_path_targets_external_drive():
    assert DEFAULT_DB_PATH.name == "juno.db"
    assert DEFAULT_DB_PATH.parent.name == "data"


def test_sqlite_wal_and_performance_pragmas(tmp_path: Path):
    db = JunoDatabase(tmp_path / "juno_test.db")
    pragmas = db.get_pragmas()
    assert pragmas["journal_mode"] == "wal"
    assert pragmas["synchronous"] == 1  # NORMAL
    assert pragmas["mmap_size"] >= 67108864
    assert pragmas["foreign_keys"] == 1


def test_idempotent_migrations_and_defaults(tmp_path: Path):
    db = JunoDatabase(tmp_path / "juno_test.db")
    db.migrate()  # Safe to run repeatedly
    workspaces = db.list_workspaces()
    assert len(workspaces) == 1
    assert workspaces[0]["name"] == "Personal"

    settings = db.get_all_settings()
    assert settings["theme"] == "paul"
    assert settings["model"] == "qwen3:4b"
    assert settings["think_off"] is True


def test_tasks_reminders_workflow_crud(tmp_path: Path):
    db = JunoDatabase(tmp_path / "juno_test.db")

    ws = db.create_workspace("Study", color="#cf5672")
    assert ws["name"] == "Study"

    task = db.create_task("Write Phase 1 tests", start_date="2026-12-17", days=3, workspace_id=ws["id"])
    assert task["days"] == 3
    assert task["done"] == 0

    updated = db.update_task(task["id"], done=True, days=4)
    assert updated is not None
    assert updated["done"] == 1
    assert updated["days"] == 4
    assert len(db.list_tasks(workspace_id=ws["id"], include_done=False)) == 0
    assert db.delete_task(task["id"]) is True
    assert db.get_task(task["id"]) is None

    rem = db.create_reminder("Drink water", "2026-12-17T10:00")
    assert rem["notified"] == 0
    rem_done = db.update_reminder(rem["id"], done=True, notified=True)
    assert rem_done is not None and rem_done["done"] == 1 and rem_done["notified"] == 1
    assert db.delete_reminder(rem["id"]) is True

    n1 = db.create_workflow_node("Draft", x=100, y=100)
    n2 = db.create_workflow_node("Review", x=320, y=140)
    edge = db.create_workflow_edge(n1["id"], n2["id"], label="next")
    assert edge["source_id"] == n1["id"] and edge["target_id"] == n2["id"]
    assert len(db.list_workflow_nodes()) == 2
    assert len(db.list_workflow_edges()) == 1


def test_fts5_search_chats_memory_and_lexicon(tmp_path: Path):
    db = JunoDatabase(tmp_path / "juno_test.db")

    db.add_chat_message("user", "I watched the rain over Paris from my window sill.")
    db.add_chat_message("assistant", "That sounds calm and comforting.")
    hits = db.search_chats("Paris rain")
    assert len(hits) == 1
    assert "Paris" in hits[0]["content"]

    db.create_memory_note("Coffee preference", "Prefers oat milk latte in the morning", tags="food,morning", pinned=True)
    mem_hits = db.search_memory_notes("latte")
    assert len(mem_hits) == 1
    assert mem_hits[0]["title"] == "Coffee preference"

    db.add_lexicon_entry("butterfly", "paruparo", "alibangbang", pos="noun")
    lex_hits = db.search_lexicon_fts("alibangbang")
    assert len(lex_hits) == 1
    assert lex_hits[0]["en"] == "butterfly"

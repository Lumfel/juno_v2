"""Unit & FastAPI integration tests for Phase 8 Juno Study & Flashcards (100% offline SM-2)."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import JunoDatabase, StudyService, compute_sm2, parse_cloze


def test_sm2_algorithm_intervals_ease_and_again_reset():
    # First Good -> 1 day, rep 1
    r1 = compute_sm2(rating="good", ease_factor=2.5, interval_days=0, repetitions=0)
    assert r1["repetitions"] == 1
    assert r1["interval_days"] == 1
    assert r1["ease_factor"] >= 2.4

    # Second Good -> 6 days, rep 2
    r2 = compute_sm2(
        rating="good",
        ease_factor=r1["ease_factor"],
        interval_days=r1["interval_days"],
        repetitions=r1["repetitions"],
    )
    assert r2["repetitions"] == 2
    assert r2["interval_days"] == 6

    # Third Good -> ~15 days
    r3 = compute_sm2(
        rating="good",
        ease_factor=r2["ease_factor"],
        interval_days=r2["interval_days"],
        repetitions=r2["repetitions"],
    )
    assert r3["repetitions"] == 3
    assert r3["interval_days"] >= 14

    # Easy gives longer interval & raises ease factor
    r_easy = compute_sm2(rating="easy", ease_factor=2.5, interval_days=0, repetitions=0)
    assert r_easy["interval_days"] == 4
    assert r_easy["ease_factor"] > 2.5

    # Again resets repetitions to 0 and respects 1.3 ease floor
    r_again = compute_sm2(rating="again", ease_factor=1.35, interval_days=15, repetitions=3)
    assert r_again["repetitions"] == 0
    assert r_again["interval_days"] == 0
    assert r_again["ease_factor"] == 1.3


def test_cloze_deletion_parser_with_and_without_hints():
    parsed = parse_cloze("In accounting, {{c1::Assets::left side}} = Liabilities + {{c1::Equity}}.")
    assert parsed["has_cloze"] is True
    assert parsed["prompt"] == "In accounting, [left side] = Liabilities + […]."
    assert parsed["answer"] == "In accounting, Assets = Liabilities + Equity."
    assert parsed["targets"] == ["Assets", "Equity"]


def test_study_fastapi_crud_reviews_streaks_and_quick_add(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "study.db",
        dictionary_db_path=tmp_path / "dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    # Seed starter deck when empty
    r_decks = client.get("/api/study/decks", params={"seed_if_empty": "true"})
    assert r_decks.status_code == 200
    assert len(r_decks.json()["decks"]) == 1
    starter_id = r_decks.json()["decks"][0]["id"]
    assert r_decks.json()["decks"][0]["card_count"] == 3

    # Create a custom deck + Cloze card + safe gallery attachment (path traversal stripped)
    r_new = client.post("/api/study/decks", json={"name": "Hiligaynon & Art", "description": "Vocab"})
    assert r_new.status_code == 201
    deck_id = r_new.json()["deck"]["id"]

    r_card = client.post(
        "/api/study/cards",
        json={
            "deck_id": deck_id,
            "cloze_text": "Hiligaynon for heart is {{c1::kasingkasing::noun}}.",
            "tags": "hil, vocab",
            "image_filename": "poster_01.png",
        },
    )
    assert r_card.status_code == 201
    card = r_card.json()["card"]
    assert card["cloze_parsed"]["has_cloze"] is True
    assert card["image_url"] == "/gallery/poster_01.png"

    r_bad_img = client.post(
        "/api/study/cards",
        json={"deck_id": deck_id, "front": "Safe", "back": "Path", "image_filename": "../../secret.png"},
    )
    assert r_bad_img.status_code == 201
    assert r_bad_img.json()["card"]["image_filename"] == ""

    # Submit SM-2 reviews (1 Good, 1 Again -> 50% retention, 1-day streak, 0 AI)
    r_rev1 = client.post(f"/api/study/cards/{card['id']}/review", json={"rating": "good"})
    assert r_rev1.status_code == 200
    assert r_rev1.json()["used_ai"] is False
    assert r_rev1.json()["card"]["repetitions"] == 1
    assert r_rev1.json()["card"]["interval_days"] == 1
    assert r_rev1.json()["stats"]["streak_days"] == 1
    assert r_rev1.json()["stats"]["retention_pct"] == 100.0

    r_rev2 = client.post(f"/api/study/cards/{r_bad_img.json()['card']['id']}/review", json={"rating": "again"})
    assert r_rev2.status_code == 200
    assert r_rev2.json()["stats"]["retention_pct"] == 50.0
    assert r_rev2.json()["stats"]["reviewed_today"] == 2

    # 1-click Quick-Add from Word / Dictionary / Translator
    r_qa = client.post(
        "/api/study/quick-add",
        json={
            "front": "serendipity (EN)",
            "back": "Happy accidental discovery.",
            "tags": "en, literary",
            "deck_name": "Word & Dictionary",
        },
    )
    assert r_qa.status_code == 201
    assert r_qa.json()["deck_name"] == "Word & Dictionary"

    # Cleanup checks
    assert client.delete(f"/api/study/cards/{card['id']}").status_code == 200
    assert client.delete(f"/api/study/decks/{starter_id}").status_code == 200

"""Unit & FastAPI integration tests for Phase 5 Full Offline Dictionary & Formal/Casual Register."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import (
    DEFAULT_DICTIONARY_DB_PATH,
    DICTIONARY_LANGS,
    SLANG_ERAS,
    GrammarEngine,
    JunoDatabase,
    OfflineDictionary,
)


def test_offline_dictionary_wal_fts5_multilingual_and_slang_eras(tmp_path: Path):
    assert str(DEFAULT_DICTIONARY_DB_PATH).lower().startswith(r"g:\june\juno_v2\data")
    dict_db = tmp_path / "dictionary.db"
    od = OfflineDictionary(dict_db)

    st = od.stats()
    assert st["used_ai"] is False
    assert st["total_entries"] >= 350
    for lang in DICTIONARY_LANGS:
        assert st["by_lang"][lang] >= 60
    for era in SLANG_ERAS:
        assert st["by_era"][era] >= 15

    # Cross-language lookup across EN / HIL / TL / ES
    lk_hil = od.lookup("kasingkasing")
    assert lk_hil["used_ai"] is False
    assert any(e["lang"] == "hil" and e["word"].lower() == "kasingkasing" for e in lk_hil["exact"])
    assert any(e["lang"] == "es" and e["word"].lower() == "corazón" for e in lk_hil["cross_matches"])

    # Generational Slang & Era filters (Boomer -> Gen Z)
    for era_name, sample_word in (
        ("Boomer", "groovy"),
        ("Gen X", "chillax"),
        ("Millennial", "lowkey"),
        ("Gen Z", "rizz"),
    ):
        res = od.search(sample_word, era=era_name)
        assert res["used_ai"] is False
        assert any(
            e["word"].lower() == sample_word and e["era"] == era_name and e["plain_meaning"]
            for e in res["entries"]
        )

    # Slang-only browse returns tagged slang entries
    slang_res = od.search("", slang_only=True, limit=50)
    assert slang_res["count"] >= 40
    assert all(e["era"] or e["register"] == "slang" for e in slang_res["entries"])


def test_offline_dictionary_csv_and_jsonl_pack_import(tmp_path: Path):
    od = OfflineDictionary(tmp_path / "pack_dict.db")

    csv_pack = (
        "word,lang,pos,definition,synonyms,era,plain_meaning\n"
        'kalipay,hil,noun,"Deep joy and gladness.","sadya;kasadya","","joy"\n'
        'glimmercore,en,noun,"Soft luminous aesthetic.","sparkle","Gen Z","gentle glow aesthetic"\n'
    ).encode("utf-8")
    r_csv = od.import_pack(csv_pack, filename="community_pack.csv")
    assert r_csv["imported"] == 2
    assert r_csv["skipped"] == 0
    assert r_csv["used_ai"] is False

    jsonl_pack = (
        '{"word":"brisa","lang":"es","pos":"noun","definition":"Gentle coastal breeze.","synonyms":["viento"]}\n'
        '{"word":"invalid_lang","lang":"xx","definition":"Ignored entry."}\n'
    ).encode("utf-8")
    r_jsonl = od.import_pack(jsonl_pack, filename="spanish_extra.jsonl")
    assert r_jsonl["imported"] == 1
    assert r_jsonl["skipped"] == 1

    lk = od.lookup("kalipay", lang="hil")
    assert any(e["word"] == "kalipay" and e["source"] == "pack" for e in lk["exact"])
    lk_es = od.lookup("brisa", lang="es")
    assert any(e["word"] == "brisa" for e in lk_es["exact"])


def test_grammar_formal_vs_casual_register_handles_generational_slang(tmp_path: Path):
    db = JunoDatabase(tmp_path / "gram_reg.db")
    od = OfflineDictionary(tmp_path / "dict_reg.db")
    eng = GrammarEngine(db, dictionary=od)

    creative_text = "That groovy synth line is lowkey bussin and has serious rizz, we gotta chillax."

    # Casual / Creative register: zero red spelling errors for recognized generational slang
    res_casual = eng.check(creative_text, dialect="en-US", register="casual")
    assert res_casual["register"] == "casual"
    assert res_casual["used_ai"] is False
    assert res_casual["counts"]["spelling"] == 0
    assert not any(f["rule_id"] == "style_formal_slang" for f in res_casual["findings"])

    # Formal register: recognized slang flagged as gentle Purple style note (not Red spelling typo)
    res_formal = eng.check(creative_text, dialect="en-US", register="formal")
    assert res_formal["register"] == "formal"
    assert res_formal["counts"]["spelling"] == 0
    formal_slang = [f for f in res_formal["findings"] if f["rule_id"] == "style_formal_slang"]
    assert len(formal_slang) >= 4
    assert all(f["category"] == "style" for f in formal_slang)

    # Real misspellings are still caught in Casual / Creative register
    res_typo = eng.check("That groovy track will recieve applause.", dialect="en-US", register="casual")
    assert any(f["category"] == "spelling" and f["original"].lower() == "recieve" for f in res_typo["findings"])


def test_phase5_dictionary_and_register_fastapi_endpoints(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "api_p5.db",
        dictionary_db_path=tmp_path / "api_dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    r_stats = client.get("/api/dictionary/stats")
    assert r_stats.status_code == 200
    assert r_stats.json()["total_entries"] >= 350

    r_search = client.get("/api/dictionary/search", params={"q": "bussin", "era": "Gen Z"})
    assert r_search.status_code == 200
    assert any(e["word"] == "bussin" and e["era"] == "Gen Z" for e in r_search.json()["entries"])

    r_lookup = client.get("/api/dictionary/lookup/gugma")
    assert r_lookup.status_code == 200
    assert any(e["lang"] == "hil" for e in r_lookup.json()["exact"])

    r_add = client.post(
        "/api/dictionary/entries",
        json={
            "word": "tala",
            "lang": "tl",
            "pos": "noun",
            "definition": "Bright morning or evening star.",
            "synonyms": ["bituin"],
            "examples": ["Kumikislap ang tala sa gabing tahimik."],
        },
    )
    assert r_add.status_code == 201
    assert r_add.json()["entry"]["word"] == "tala"

    r_imp = client.post(
        "/api/dictionary/import",
        files={"file": ("extra.csv", b"word,lang,pos,definition\npahuway,hil,verb,To rest calmly.\n", "text/csv")},
    )
    assert r_imp.status_code == 200
    assert r_imp.json()["imported"] == 1

    # Bad extension rejected cleanly
    r_bad = client.post(
        "/api/dictionary/import",
        files={"file": ("bad.txt", b"hello", "text/plain")},
    )
    assert r_bad.status_code == 400

    # Grammar API honors register=casual vs register=formal
    r_cas = client.post(
        "/api/grammar/check",
        json={"text": "This lo-fi groove is lowkey bussin.", "dialect": "en-US", "register": "casual"},
    )
    assert r_cas.status_code == 200
    assert r_cas.json()["register"] == "casual"
    assert r_cas.json()["counts"]["spelling"] == 0

    r_frm = client.post(
        "/api/grammar/check",
        json={"text": "This lo-fi groove is lowkey bussin.", "dialect": "en-US", "register": "formal"},
    )
    assert r_frm.status_code == 200
    assert r_frm.json()["register"] == "formal"
    assert any(f["rule_id"] == "style_formal_slang" for f in r_frm.json()["findings"])

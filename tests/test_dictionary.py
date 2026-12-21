"""Unit & FastAPI integration tests for Phase 3 Authoritative Offline Dictionary (0 AI, 0 slang bloat)."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import (
    DEFAULT_DICTIONARY_DB_PATH,
    DICTIONARY_LANGS,
    OfflineDictionary,
    lemmatize_word,
)

FORBIDDEN_SLANG_KEYS = {"era", "era_years", "register", "plain_meaning", "slang_only", "by_era", "slang_total"}


def test_offline_dictionary_clean_schema_no_slang_or_era_labels(tmp_path: Path):
    expected_data_dir = (Path(__file__).resolve().parents[1] / "data").resolve()
    assert DEFAULT_DICTIONARY_DB_PATH.resolve().parent == expected_data_dir

    od = OfflineDictionary(tmp_path / "dictionary.db")
    st = od.stats()
    assert st["used_ai"] is False
    assert st["total_entries"] >= 1400
    assert FORBIDDEN_SLANG_KEYS.isdisjoint(st.keys())
    for lang in DICTIONARY_LANGS:
        assert st["by_lang"][lang] >= 80

    # Verify search returns clean fields only (zero slang/era/register clutter)
    res = od.search("love")
    assert res["used_ai"] is False
    assert FORBIDDEN_SLANG_KEYS.isdisjoint(res.keys())
    assert len(res["entries"]) >= 1
    entry = res["entries"][0]
    assert FORBIDDEN_SLANG_KEYS.isdisjoint(entry.keys())
    assert set(entry.keys()) >= {
        "word",
        "lang",
        "phonetic",
        "part_of_speech",
        "definitions",
        "synonyms",
        "antonyms",
        "examples",
    }
    assert isinstance(entry["definitions"], list) and len(entry["definitions"]) >= 1

    # Verify generational slang entries were completely purged
    for removed in ("rizz", "bussin", "groovy", "chillax", "lowkey", "no cap"):
        lk = od.lookup(removed)
        assert lk["exact"] == []


def test_offline_dictionary_morphological_lemmatization_multilingual(tmp_path: Path):
    od = OfflineDictionary(tmp_path / "lemma_dict.db")

    # English irregular & regular inflections
    assert "run" in lemmatize_word("running", "en")
    assert "study" in lemmatize_word("studies", "en")
    assert "go" in lemmatize_word("went", "en")
    assert "write" in lemmatize_word("written", "en")

    # Tagalog & Hiligaynon Austronesian affix & CV-reduplication lemmatization
    assert "lakat" in lemmatize_word("naglakat", "hil")
    assert "kain" in lemmatize_word("kumakain", "tl")
    assert "basa" in lemmatize_word("nagbabasa", "tl")
    assert "kaon" in lemmatize_word("nagakaon", "hil")
    assert "sulat" in lemmatize_word("sumulat", "tl")

    # End-to-end dictionary lookup resolves inflected surface forms to headwords
    lk_run = od.lookup("running", lang="en")
    assert lk_run["resolved_lemma"] == "run"
    assert any(e["word"].lower() == "run" for e in lk_run["exact"])

    lk_studies = od.lookup("studies", lang="en")
    assert lk_studies["resolved_lemma"] == "study"
    assert any(e["word"].lower() == "study" for e in lk_studies["exact"])

    lk_hil = od.lookup("naglakat", lang="hil")
    assert lk_hil["resolved_lemma"] == "lakat"
    assert any(e["word"].lower() == "lakat" and e["lang"] == "hil" for e in lk_hil["exact"])

    lk_tl = od.lookup("kumakain", lang="tl")
    assert lk_tl["resolved_lemma"] == "kain"
    assert any(e["word"].lower() == "kain" and e["lang"] == "tl" for e in lk_tl["exact"])

    # Cross-language lookup across EN / HIL / TL / ES
    lk_heart = od.lookup("kasingkasing")
    assert any(e["lang"] == "hil" and e["word"].lower() == "kasingkasing" for e in lk_heart["exact"])
    assert any(e["lang"] == "es" and e["word"].lower() == "corazón" for e in lk_heart["cross_matches"])


def test_offline_dictionary_csv_jsonl_kaikki_and_wordnet_pack_import(tmp_path: Path):
    od = OfflineDictionary(tmp_path / "pack_dict.db")

    # 1. Standard CSV pack
    csv_pack = (
        "word,lang,phonetic,part_of_speech,definition,synonyms,examples\n"
        'kalipay,hil,/ka.ˈli.paj/,noun,"Deep joy and gladness.","sadya;kasadya","Puno sang kalipay ang balay."\n'
    ).encode("utf-8")
    r_csv = od.import_pack(csv_pack, filename="community_pack.csv")
    assert r_csv["imported"] == 1
    assert r_csv["skipped"] == 0
    assert r_csv["used_ai"] is False

    # 2. Wiktionary Kaikki JSONL format
    kaikki_pack = (
        '{"word":"brisa","lang_code":"es","pos":"noun","sounds":[{"ipa":"/ˈbɾi.sa/"}],'
        '"senses":[{"glosses":["A gentle coastal breeze."],"synonyms":[{"word":"viento"}],'
        '"examples":[{"text":"La brisa marina refrescó la tarde."}]}]}\n'
        '{"word":"ignored_entry","lang_code":"xx","pos":"noun","senses":[{"glosses":["Unsupported lang"]}]}\n'
    ).encode("utf-8")
    r_kaikki = od.import_pack(kaikki_pack, filename="kaikki_es.jsonl")
    assert r_kaikki["imported"] == 1
    assert r_kaikki["skipped"] == 1

    # 3. WordNet TSV format (`lemma\tpos\tdefinition\tsynonyms`)
    wn_tsv = (
        "perspicacious\ta\tHaving a ready insight into and understanding of things.\tastute;shrewd\n"
        "equanimity\tn\tMental calmness and composure in difficult situations.\tcomposure;poise\n"
    ).encode("utf-8")
    r_wn = od.import_pack(wn_tsv, filename="wordnet_core.tsv")
    assert r_wn["imported"] == 2
    assert r_wn["skipped"] == 0

    lk_hil = od.lookup("kalipay", lang="hil")
    assert any(e["word"] == "kalipay" and e["phonetic"] == "/ka.ˈli.paj/" for e in lk_hil["exact"])

    lk_es = od.lookup("brisa", lang="es")
    assert any(e["word"] == "brisa" and e["phonetic"] == "/ˈbɾi.sa/" and "viento" in e["synonyms"] for e in lk_es["exact"])

    lk_wn = od.lookup("perspicacious", lang="en")
    assert any(e["word"] == "perspicacious" and e["part_of_speech"] == "adjective" for e in lk_wn["exact"])


def test_dictionary_fastapi_endpoints_clean(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "api_p3.db",
        dictionary_db_path=tmp_path / "api_dict.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    r_stats = client.get("/api/dictionary/stats")
    assert r_stats.status_code == 200
    stats_body = r_stats.json()
    assert stats_body["total_entries"] >= 1400
    assert FORBIDDEN_SLANG_KEYS.isdisjoint(stats_body.keys())

    r_search = client.get("/api/dictionary/search", params={"q": "serendipity"})
    assert r_search.status_code == 200
    s_body = r_search.json()
    assert FORBIDDEN_SLANG_KEYS.isdisjoint(s_body.keys())
    assert any(e["word"] == "serendipity" for e in s_body["entries"])

    r_lookup = client.get("/api/dictionary/lookup/naglakat", params={"lang": "hil"})
    assert r_lookup.status_code == 200
    l_body = r_lookup.json()
    assert l_body["resolved_lemma"] == "lakat"
    assert any(e["word"] == "lakat" and e["lang"] == "hil" for e in l_body["exact"])

    r_add = client.post(
        "/api/dictionary/entries",
        json={
            "word": "tala",
            "lang": "tl",
            "phonetic": "/ˈta.laʔ/",
            "part_of_speech": "noun",
            "definitions": ["Bright morning or evening star."],
            "synonyms": ["bituin"],
            "examples": ["Kumikislap ang tala sa gabing tahimik."],
        },
    )
    assert r_add.status_code == 201
    added = r_add.json()["entry"]
    assert added["word"] == "tala"
    assert added["phonetic"] == "/ˈta.laʔ/"
    assert FORBIDDEN_SLANG_KEYS.isdisjoint(added.keys())

    r_imp = client.post(
        "/api/dictionary/import",
        files={"file": ("extra.csv", b"word,lang,part_of_speech,definition\npahuway,hil,verb,To rest calmly.\n", "text/csv")},
    )
    assert r_imp.status_code == 200
    assert r_imp.json()["imported"] == 1

    # Unsupported extension rejected cleanly
    r_bad = client.post(
        "/api/dictionary/import",
        files={"file": ("bad.txt", b"hello", "text/plain")},
    )
    assert r_bad.status_code == 400

"""Unit tests for backend.core.translator (6-stage non-AI EN <-> TL <-> HIL RBMT pipeline)."""

from pathlib import Path

from backend.core.db import JunoDatabase
from backend.core.translator import OfflineTranslator


def test_phrase_trie_en_tl_hil_zero_ai(tmp_path: Path):
    db = JunoDatabase(tmp_path / "translator.db")
    tr = OfflineTranslator(db)

    res_tl = tr.translate("Good morning!", source_lang="en", target_lang="tl")
    assert res_tl.used_ai is False
    assert res_tl.translated_text == "Magandang umaga!"
    assert "good morning" in res_tl.stages["2_matched_phrases"]

    res_hil = tr.translate("Good morning!", source_lang="en", target_lang="hil")
    assert res_hil.used_ai is False
    assert res_hil.translated_text == "Maayong aga!"

    res_back = tr.translate("Madamo nga salamat!", source_lang="hil", target_lang="en")
    assert res_back.translated_text == "Thank you!"


def test_svo_vso_transfer_and_austronesian_affix_analyzer(tmp_path: Path):
    db = JunoDatabase(tmp_path / "translator_vso.db")
    tr = OfflineTranslator(db)

    # EN SVO -> HIL VSO
    en_to_hil = tr.translate("I eat rice", source_lang="en", target_lang="hil")
    assert en_to_hil.stages["5_transfer_rule"] == "SVO->VSO"
    assert en_to_hil.translated_text == "Nagakaon ako sang kan-on"

    # EN SVO (past) -> TL VSO
    en_to_tl = tr.translate("I ate rice", source_lang="en", target_lang="tl")
    assert en_to_tl.stages["5_transfer_rule"] == "SVO->VSO"
    assert en_to_tl.translated_text == "Nagkain ako ng kanin"

    # TL VSO with <um> + CV reduplication -> EN SVO progressive
    tl_to_en = tr.translate("Kumakain ako ng kanin", source_lang="tl", target_lang="en")
    assert tl_to_en.stages["5_transfer_rule"] == "VSO->SVO"
    assert tl_to_en.translated_text == "I am eating rice"
    verb_morph = tl_to_en.morphemes[0]
    assert verb_morph["root"] == "kain"
    assert "<um>" in verb_morph["affixes"]
    assert verb_morph["aspect"] == "progressive"

    # HIL VSO with naga- -> EN SVO progressive
    hil_to_en = tr.translate("Nagakaon ako sang kan-on", source_lang="hil", target_lang="en")
    assert hil_to_en.translated_text == "I am eating rice"
    assert hil_to_en.morphemes[0]["root"] == "kaon"
    assert "naga-" in hil_to_en.morphemes[0]["affixes"]

    # TL <-> HIL preserves VSO and aligns case markers (ng <-> sang)
    tl_to_hil = tr.translate("Kumakain ako ng kanin", source_lang="tl", target_lang="hil")
    assert tl_to_hil.stages["5_transfer_rule"] == "VSO->VSO"
    assert tl_to_hil.translated_text == "Nagakaon ako sang kan-on"


def test_unknown_word_marking_and_inline_lexicon_addition(tmp_path: Path):
    db = JunoDatabase(tmp_path / "translator_unknown.db")
    tr = OfflineTranslator(db)

    first = tr.translate("I see firefly", source_lang="en", target_lang="hil")
    assert "firefly" in first.unknown_words
    assert "firefly[?]" in first.translated_text

    # User adds word inline -> subsequent translation resolves cleanly from SQLite FTS5
    tr.add_lexicon_word(en="firefly", tl="alitaptap", hil="aninipot", pos="noun")
    second = tr.translate("I see firefly", source_lang="en", target_lang="hil")
    assert second.unknown_words == []
    assert "aninipot" in second.translated_text
    assert "[?]" not in second.translated_text


def test_direct_romance_french_spanish_gender_and_conjugation(tmp_path: Path):
    db = JunoDatabase(tmp_path / "translator_romance.db")
    tr = OfflineTranslator(db)

    # Direct FR <-> ES feminine noun + article + adjective agreement
    fr_to_es = tr.translate("La belle maison", source_lang="fr", target_lang="es")
    assert fr_to_es.used_ai is False
    assert fr_to_es.stages["5_transfer_rule"] == "Romance-direct(FR<->ES)"
    assert fr_to_es.translated_text.lower() == "la hermosa casa"

    # Direct ES -> FR verb conjugation + noun
    es_to_fr = tr.translate("Yo como arroz", source_lang="es", target_lang="fr")
    assert es_to_fr.stages["5_transfer_rule"] == "Romance-direct(FR<->ES)"
    assert es_to_fr.translated_text == "Je mange riz"

    # EN -> FR adjective order & feminine agreement + elision
    en_to_fr = tr.translate("The beautiful house", source_lang="en", target_lang="fr")
    assert en_to_fr.translated_text == "La belle maison"
    en_to_es = tr.translate("The big book", source_lang="en", target_lang="es")
    assert en_to_es.translated_text == "El libro grande"


def test_japanese_tokenization_sov_svo_particles_and_romaji(tmp_path: Path):
    db = JunoDatabase(tmp_path / "translator_ja.db")
    tr = OfflineTranslator(db)

    # EN SVO -> JA SOV + particles + Hepburn Romaji
    en_to_ja = tr.translate("I eat rice", source_lang="en", target_lang="ja")
    assert en_to_ja.used_ai is False
    assert en_to_ja.stages["5_transfer_rule"] == "SVO->SOV(JA)"
    assert en_to_ja.translated_text == "私はご飯を食べます"
    assert en_to_ja.romaji == "watashi wa gohan o tabemasu"

    # JA SOV (progressive -te imasu) -> EN SVO
    ja_to_en = tr.translate("私はご飯を食べています", source_lang="ja", target_lang="en")
    assert ja_to_en.stages["5_transfer_rule"] == "SOV->SVO(JA)"
    assert ja_to_en.translated_text == "I am eating rice"

    # JA past (-mashita) -> EN past
    ja_past = tr.translate("私はご飯を食べました", source_lang="ja", target_lang="en")
    assert ja_past.translated_text == "I ate rice"


def test_english_pivot_cross_family_and_six_lang_user_lexicon(tmp_path: Path):
    from fastapi.testclient import TestClient
    from backend.api import create_app

    db = JunoDatabase(tmp_path / "translator_pivot.db")
    tr = OfflineTranslator(db)

    # Direct full-phrase match across families (HIL -> JA)
    greet = tr.translate("Maayong aga!", source_lang="hil", target_lang="ja")
    assert greet.translated_text == "おはようございます！"
    assert "ohayou gozaimasu" in greet.romaji

    # English-pivot cross-family sentence (HIL -> JA)
    piv = tr.translate("Nagakaon ako sang kan-on", source_lang="hil", target_lang="ja")
    assert piv.used_ai is False
    assert piv.stages["5_transfer_rule"].startswith("pivot(")
    assert piv.translated_text == "私はご飯を食べています"
    assert piv.romaji == "watashi wa gohan o tabete imasu"

    # 6-language inline user lexicon via FastAPI
    app = create_app(mode="web", db_path=tmp_path / "api_tr.db", music_dir=tmp_path / "music")
    client = TestClient(app)
    r_add = client.post(
        "/api/lexicon",
        json={
            "en": "lantern",
            "tl": "parol",
            "hil": "parol",
            "fr": "lanterne",
            "es": "linterna",
            "ja": "提灯",
            "ja_romaji": "chouchin",
            "pos": "noun",
            "gender": "f",
        },
    )
    assert r_add.status_code == 201
    r_tr = client.post("/api/translate", json={"text": "lantern", "source_lang": "en", "target_lang": "ja"})
    assert r_tr.status_code == 200
    assert r_tr.json()["translated_text"] == "提灯"
    assert r_tr.json()["romaji"] == "chouchin"


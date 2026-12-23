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


def test_phase4_morphological_matrix_and_enclitic_ordering(tmp_path: Path):
    from backend.core.translator import (
        decompose_austronesian_matrix,
        sort_enclitic_cluster,
    )

    db = JunoDatabase(tmp_path / "phase4_morph.db")
    tr = OfflineTranslator(db)

    # Expanded offline seed lexicon should be far beyond the old 141 rows
    assert db.count_lexicon() >= 380

    # Actor focus + CV reduplication (progressive)
    v_prog = decompose_austronesian_matrix("nagbabasa", "tl", tr._lookup_exact)
    assert v_prog.root == "basa"
    assert v_prog.focus_role == "actor"
    assert v_prog.aspect_tense == "progressive"

    # Patient focus (`gin-` completed in Hiligaynon)
    v_pat = decompose_austronesian_matrix("ginbasa", "hil", tr._lookup_exact)
    assert v_pat.root == "basa"
    assert v_pat.focus_role == "patient"
    assert v_pat.aspect_tense == "completed"

    # Circumfix (`ka-...-an` / `pag-...-an`)
    v_circ = decompose_austronesian_matrix("pagtulungan", "tl", tr._lookup_exact)
    assert v_circ.root == "tulong"
    assert "pag-" in v_circ.affixes and "-an" in v_circ.affixes

    # Canonical enclitic slot ordering (aspect -> limitative/intensifier -> additive -> evidential -> interrogative)
    ordered = sort_enclitic_cluster(["ba", "kuno", "gid", "na", "man"])
    assert ordered == ["na", "gid", "man", "kuno", "ba"]


def test_phase4_multi_clause_filipino_and_hiligaynon_matrix_translation(tmp_path: Path):
    db = JunoDatabase(tmp_path / "phase4_clauses.db")
    tr = OfflineTranslator(db)

    # 1. Causal + Negated + Enclitic (TL -> EN)
    r_causal = tr.translate(
        "Hindi ako kumain ng kanin dahil busog na ako",
        source_lang="tl",
        target_lang="en",
    )
    assert r_causal.used_ai is False
    assert r_causal.translated_text == "I did not eat rice because I am already full"
    assert len(r_causal.stages["clauses"]) == 2

    # 2. Causal + NP subject + Infinitive complement (HIL -> EN)
    r_hil_causal = tr.translate(
        "Naglakat ang bata sa eskwelahan bangod gusto niya magtuon",
        source_lang="hil",
        target_lang="en",
    )
    assert r_hil_causal.translated_text == "The child walked to school because he likes to study"

    # 3. Conditional + Weather verb + Contemplated negation (TL -> EN)
    r_cond = tr.translate(
        "Kung umulan, hindi ako pupunta sa paaralan",
        source_lang="tl",
        target_lang="en",
    )
    assert r_cond.translated_text == "If it rained, I will not go to school"

    # 4. Concessive + Predicate-adjective + Enclitic intensifier (HIL -> EN)
    r_conc = tr.translate(
        "Bisan mabudlay ang obra, malipayon gid sila",
        source_lang="hil",
        target_lang="en",
    )
    assert r_conc.translated_text == "Although the work is hard, they are really happy"

    # 5. Hiligaynon past negation (`wala` + verb) & patient-focus (`ginbasa niya`)
    r_neg_hil = tr.translate("Wala siya nagkaon sang tinapay kahapon", source_lang="hil", target_lang="en")
    assert r_neg_hil.translated_text == "He did not eat bread yesterday"

    r_pat = tr.translate("Ginbasa niya ang libro kahapon", source_lang="hil", target_lang="en")
    assert r_pat.translated_text == "He read the book yesterday"

    # 6. Existentials & WH-Negated Interrogatives
    r_ex_hil = tr.translate("May ara tubig sa lamesa", source_lang="hil", target_lang="en")
    assert r_ex_hil.translated_text.lower().startswith("there is water")

    r_ex_tl = tr.translate("Walang tubig sa bahay", source_lang="tl", target_lang="en")
    assert r_ex_tl.translated_text.lower().startswith("there is no water")

    r_wh = tr.translate("Bakit hindi siya pumunta sa paaralan?", source_lang="tl", target_lang="en")
    assert r_wh.translated_text == "Why did he not go to school?"


def test_phase4_ppmi_sense_disambiguation_and_direct_tl_hil_transfer(tmp_path: Path):
    from fastapi.testclient import TestClient
    from backend.api import create_app

    db = JunoDatabase(tmp_path / "phase4_ppmi.db")
    tr = OfflineTranslator(db)

    # Polysemy: `basa` -> `wet` (with `damit` + `ulan`) vs `read` (with `nag-` + `libro`)
    r_wet = tr.translate("Basa ang damit dahil sa ulan", source_lang="tl", target_lang="en")
    assert "wet" in r_wet.translated_text.lower()
    assert "read" not in r_wet.translated_text.lower()

    r_read = tr.translate("Nagbabasa ako ng libro", source_lang="tl", target_lang="en")
    assert "reading" in r_read.translated_text.lower()
    assert "wet" not in r_read.translated_text.lower()

    # Polysemy: `kita` -> `earnings` (with `negosyo`) vs `see` (verb)
    r_earn = tr.translate("Malaki ang kita ng negosyo", source_lang="tl", target_lang="en")
    assert "earnings" in r_earn.translated_text.lower()

    # Direct TL <-> HIL multi-clause transfer with enclitic clusters (zero English pivot!)
    r_tl_hil = tr.translate(
        "Kumakain na talaga ako ng kanin dahil gutom na ako",
        source_lang="tl",
        target_lang="hil",
    )
    assert "pivot(" not in str(r_tl_hil.stages.get("5_transfer_rule", ""))
    assert r_tl_hil.translated_text == "Nagakaon na gid ako sang kan-on bangod gutom na ako"

    r_hil_tl = tr.translate(
        "Nagakaon na gid ako sang kan-on bangod gutom na ako",
        source_lang="hil",
        target_lang="tl",
    )
    assert r_hil_tl.translated_text == "Nagkakain na talaga ako ng kanin dahil gutom na ako"

    r_conc_hil = tr.translate(
        "Hindi ako pumunta sa paaralan kahit na masaya ako",
        source_lang="tl",
        target_lang="hil",
    )
    assert r_conc_hil.translated_text == "Indi ako nagkadto sa eskwelahan bisan pa malipayon ako"

    # Bulk offline CSV/JSONL lexicon pack import via FastAPI
    app = create_app(mode="web", db_path=tmp_path / "api_p4.db", music_dir=tmp_path / "music")
    client = TestClient(app)
    csv_pack = b"en,tl,hil,pos\nharbor,daungan,pantalan,noun\nwhisper,bulong,hutik,verb\n"
    r_imp = client.post(
        "/api/lexicon/import",
        files={"file": ("ph_pack.csv", csv_pack, "text/csv")},
    )
    assert r_imp.status_code == 200
    assert r_imp.json()["imported"] == 2
    r_check = client.post("/api/translate", json={"text": "harbor", "source_lang": "en", "target_lang": "hil"})
    assert r_check.status_code == 200
    assert r_check.json()["translated_text"].lower() == "pantalan"


def test_translator_five_bug_fixes_and_nested_relative_clauses(tmp_path: Path):
    from backend.core.translator import decompose_austronesian_matrix
    from backend.core.translator.clause_tree import segment_clauses

    db = JunoDatabase(tmp_path / "tr_5fixes.db")
    tr = OfflineTranslator(db)

    # 1. English auxiliaries & modals map to TL/HIL aspect/modality markers with ZERO `[?]` leakage
    aux_cases = [
        ("She was working", "tl"),
        ("They were eating rice", "hil"),
        ("The road is wet", "hil"),
        ("The bags are heavy", "tl"),
        ("He kept working", "tl"),
        ("He kept working", "hil"),
        ("We could go to school", "hil"),
        ("I would eat rice", "tl"),
        ("You should study", "tl"),
        ("You should study", "hil"),
        ("She can read the book", "hil"),
    ]
    for sent, dst in aux_cases:
        res = tr.translate(sent, source_lang="en", target_lang=dst)
        assert res.used_ai is False
        assert "[?]" not in res.translated_text, f"Leaked [?] for {sent!r} -> {dst}: {res.translated_text}"

    # Verify specific modality realizations
    assert "dapat" in tr.translate("You should study", source_lang="en", target_lang="tl").translated_text.lower()
    assert "pwede" in tr.translate("She can read the book", source_lang="en", target_lang="hil").translated_text.lower()
    assert "patuloy na" in tr.translate("He kept working", source_lang="en", target_lang="tl").translated_text.lower()
    assert "padayon nga" in tr.translate("He kept working", source_lang="en", target_lang="hil").translated_text.lower()

    # 2. Consonant-cluster CV-reduplication (`trabaho` -> `nagtatrabaho` in TL, `nagatrabaho` in HIL — NEVER `nagtrtrabaho`)
    tl_work = tr.translate("She is working", source_lang="en", target_lang="tl")
    assert "nagtatrabaho" in tl_work.translated_text.lower()
    assert "nagtrtrabaho" not in tl_work.translated_text.lower()

    hil_work = tr.translate("She is working", source_lang="en", target_lang="hil")
    assert "nagatrabaho" in hil_work.translated_text.lower() or "nagaobra" in hil_work.translated_text.lower()

    # And reverse analysis of `nagtatrabaho` (TL) & `nagatrabaho` (HIL)
    v_tl_tr = decompose_austronesian_matrix("nagtatrabaho", "tl", tr._lookup_exact)
    assert v_tl_tr.root == "trabaho"
    assert v_tl_tr.aspect_tense == "progressive"
    v_hil_tr = decompose_austronesian_matrix("nagatrabaho", "hil", tr._lookup_exact)
    assert v_hil_tr.root == "trabaho"
    assert v_hil_tr.aspect_tense == "progressive"

    # 3. POLYSEMY_PPMI_MATRIX: `basa` (predicate wet vs verbal read) & `bata` (`child` after agent marker `ng`/`sang`, never `robe`)
    basa_wet = tr.translate("Basa ang papel", source_lang="tl", target_lang="en")
    assert "wet" in basa_wet.translated_text.lower()
    assert "read" not in basa_wet.translated_text.lower()

    basa_read_tl = tr.translate("Binasa ng bata ang libro", source_lang="tl", target_lang="en")
    assert "child" in basa_read_tl.translated_text.lower()
    assert "robe" not in basa_read_tl.translated_text.lower()
    assert "read" in basa_read_tl.translated_text.lower()

    basa_read_hil = tr.translate("Ginbasa sang bata ang libro", source_lang="hil", target_lang="en")
    assert "child" in basa_read_hil.translated_text.lower()
    assert "robe" not in basa_read_hil.translated_text.lower()
    assert "read" in basa_read_hil.translated_text.lower()

    # 4. Everyday TL/HIL roots (`mabaskog`, `gihapon`, `merkado`, `bugas`, `trabaho`, causal `kay`) + post-head enclitic placement
    hil_roots = tr.translate(
        "Nagatrabaho gihapon siya sa merkado kay mabaskog ang ulan",
        source_lang="hil",
        target_lang="en",
    )
    assert "[?]" not in hil_roots.translated_text
    assert "because" in hil_roots.translated_text.lower()
    assert "market" in hil_roots.translated_text.lower()
    assert "strong" in hil_roots.translated_text.lower()
    assert "still" in hil_roots.translated_text.lower()

    hil_bugas = tr.translate("Nagbakal ang bata sang bugas sa merkado", source_lang="hil", target_lang="en")
    assert "[?]" not in hil_bugas.translated_text
    assert "rice" in hil_bugas.translated_text.lower()
    assert "market" in hil_bugas.translated_text.lower()

    # Post-head enclitic enforcement: `mabug-at gid`, NEVER `gid mabug-at`
    en_heavy_hil = tr.translate("The bag is really heavy", source_lang="en", target_lang="hil")
    assert "mabug-at gid" in en_heavy_hil.translated_text.lower()
    assert "gid mabug-at" not in en_heavy_hil.translated_text.lower()

    # 5. Nested `na`/`nga` relative clauses + tense & polarity propagation across sub-clauses
    nested_clauses = segment_clauses(
        "nagbakal ang bata nga wala nagkaon sang kan-on sang bugas kay mabaskog ang ulan".split(),
        "hil",
    )
    assert len(nested_clauses) == 2
    assert len(nested_clauses[0].children) == 1
    assert nested_clauses[0].children[0].relation == "relative"
    assert nested_clauses[0].children[0].polarity == "negative"
    assert nested_clauses[0].polarity == "affirmative"
    assert nested_clauses[0].tense == "completed"
    assert nested_clauses[1].inherited_tense == "completed"

    # End-to-end nested `nga` relative clause (HIL -> EN)
    r_nested_hil = tr.translate(
        "Nagbakal ang bata nga naglakat sa merkado sang bugas",
        source_lang="hil",
        target_lang="en",
    )
    assert "[?]" not in r_nested_hil.translated_text
    assert r_nested_hil.translated_text == "The child who walked to market bought rice"

    # End-to-end nested `nga` relative with patient focus & post-head intensifier (HIL -> EN)
    r_nested_pat = tr.translate(
        "Mabug-at gid ang bugas nga ginbakal sang bata",
        source_lang="hil",
        target_lang="en",
    )
    assert "[?]" not in r_nested_pat.translated_text
    low_np = r_nested_pat.translated_text.lower()
    assert "rice that the child bought" in low_np
    assert "heavy" in low_np
    assert "robe" not in low_np

    # End-to-end nested `na` relative clause with isolated negation + causal `dahil` (TL -> EN)
    r_nested_tl = tr.translate(
        "Naglakad ang bata na hindi kumain ng kanin dahil malakas ang ulan",
        source_lang="tl",
        target_lang="en",
    )
    assert "[?]" not in r_nested_tl.translated_text
    low_nt = r_nested_tl.translated_text.lower()
    assert "the child who did not eat rice walked" in low_nt
    assert "because" in low_nt




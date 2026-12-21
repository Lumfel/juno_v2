"""Unit & API integration tests for Phase 5 Pure-Algorithm US/UK Grammar Engine."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import (
    CATEGORY_COLORS,
    GrammarEngine,
    JunoDatabase,
    SymSpellIndex,
    ViterbiPOSTagger,
    compute_readability,
)


def test_grammar_engine_categories_colors_and_zero_ai(tmp_path: Path):
    db = JunoDatabase(tmp_path / "grammar.db")
    engine = GrammarEngine(db)

    sample = (
        "In order to organise our favourite colour palette, i recieved a apple "
        "and we could of finished the the draft."
    )
    res = engine.check(sample, dialect="en-US")
    assert res["used_ai"] is False
    assert res["dialect"] == "en-US"

    cats = {f["category"] for f in res["findings"]}
    assert {"spelling", "grammar", "style", "dialect"}.issubset(cats)

    # Verify exact color tokens per category
    for f in res["findings"]:
        assert f["color"] == CATEGORY_COLORS[f["category"]]

    # Specific findings verification
    originals = {(f["category"], f["original"].lower()) for f in res["findings"]}
    assert ("spelling", "recieved") in originals
    assert ("grammar", "the the") in originals
    assert ("grammar", "a apple") in originals
    assert ("grammar", "could of") in originals
    assert ("grammar", "i") in originals
    assert ("style", "in order to") in originals
    assert ("dialect", "colour") in originals
    assert ("dialect", "favourite") in originals
    assert ("dialect", "organise") in originals


def test_grammar_dialect_switching_and_one_click_conversion(tmp_path: Path):
    db = JunoDatabase(tmp_path / "dialect.db")
    engine = GrammarEngine(db)

    us_text = "My favorite color in the theater center is gray, and we traveled to organize it."
    # Under en-GB, US spellings are flagged as dialect findings (Teal)
    gb_check = engine.check(us_text, dialect="en-GB")
    dialect_words = {f["original"].lower() for f in gb_check["findings"] if f["category"] == "dialect"}
    assert {"favorite", "color", "theater", "center", "gray", "traveled", "organize"}.issubset(dialect_words)

    # 1-click convert US -> UK
    to_gb = engine.convert_dialect(us_text, target_dialect="en-GB")
    assert to_gb["used_ai"] is False
    assert to_gb["change_count"] == 7
    assert "favourite" in to_gb["converted_text"]
    assert "colour" in to_gb["converted_text"]
    assert "theatre" in to_gb["converted_text"]
    assert "centre" in to_gb["converted_text"]
    assert "grey" in to_gb["converted_text"]
    assert "travelled" in to_gb["converted_text"]
    assert "organise" in to_gb["converted_text"]

    # Round-trip UK -> US restores American spellings cleanly
    back_us = engine.convert_dialect(to_gb["converted_text"], target_dialect="en-US")
    assert back_us["converted_text"] == us_text


def test_personal_dictionary_persistence_and_readability(tmp_path: Path):
    db = JunoDatabase(tmp_path / "dict.db")
    engine = GrammarEngine(db)

    text = "The zylophonix module renders smoothly."
    before = engine.check(text, dialect="en-US")
    assert any(f["category"] == "spelling" and f["original"] == "zylophonix" for f in before["findings"])

    # Add to persisted SQLite personal dictionary -> warning disappears
    engine.add_dictionary_word("zylophonix", notes="Project codename")
    after = engine.check(text, dialect="en-US")
    assert not any(f["original"] == "zylophonix" for f in after["findings"])

    # Removing restores spelling finding
    assert engine.remove_dictionary_word("zylophonix") is True
    again = engine.check(text, dialect="en-US")
    assert any(f["original"] == "zylophonix" for f in again["findings"])

    # Readability metrics
    r = compute_readability("This is a short, clear sentence. Writing well helps everyone read faster.")
    assert r["words"] == 12
    assert r["sentences"] == 2
    assert 0.0 <= r["flesch_reading_ease"] <= 100.0
    assert r["reading_time_seconds"] >= 1


def test_grammar_fastapi_endpoints(tmp_path: Path):
    app = create_app(mode="web", db_path=tmp_path / "api_gram.db", music_dir=tmp_path / "music")
    client = TestClient(app)

    chk = client.post(
        "/api/grammar/check",
        json={"text": "We must optimise this colour.", "dialect": "en-US"},
    )
    assert chk.status_code == 200
    body = chk.json()
    assert body["used_ai"] is False
    assert body["counts"]["dialect"] >= 2

    conv = client.post(
        "/api/grammar/convert-dialect",
        json={"text": "We must optimise this colour.", "target_dialect": "en-US"},
    )
    assert conv.status_code == 200
    assert conv.json()["converted_text"] == "We must optimize this color."

    added = client.post("/api/grammar/dictionary", json={"word": "JunoDeck", "notes": "Brand"})
    assert added.status_code == 201
    listed = client.get("/api/grammar/dictionary")
    assert listed.status_code == 200
    assert any(w["word"] == "JunoDeck" for w in listed.json()["words"])

    removed = client.delete("/api/grammar/dictionary/JunoDeck")
    assert removed.status_code == 200
    assert removed.json()["deleted"] is True


def test_grammar_sentence_diffs_oxford_comma_clarity_and_delivery(tmp_path: Path):
    db = JunoDatabase(tmp_path / "phase_a_grammar.db")
    engine = GrammarEngine(db)

    text = (
        "IT has changed the way how information, communication and services are managed in the community. "
        "In the context of residential subdivisions, we are gonna conduct an analysis of paper records!!"
    )
    res = engine.check(text, dialect="en-US")
    assert res["used_ai"] is False
    assert res["group_counts"]["clarity"] >= 3
    assert res["group_counts"]["delivery"] >= 2

    by_rule = {f["rule_id"]: f for f in res["findings"]}
    assert "clarity_the_way_how" in by_rule
    way_how = by_rule["clarity_the_way_how"]
    assert way_how["replacements"] == ["how"]
    assert way_how["card_title"] == "Improve your text"
    assert any(op["op"] == "delete" and "the way" in op["text"] for op in way_how["diff_ops"])
    assert "community." in way_how["sentence_text"]

    # Oxford comma detection with boxed punctuation diff op
    assert "gram_oxford_comma" in by_rule
    ox = by_rule["gram_oxford_comma"]
    assert ox["replacements"] == ["communication, and"]
    assert any(op["op"] == "punct_insert" and op["text"] == "," for op in ox["diff_ops"])

    # Academic clarity & delivery rewrites
    assert "clarity_in_the_context_of" in by_rule
    assert "clarity_nom_analyze" in by_rule
    assert "delivery_informal_gonna" in by_rule
    assert "delivery_multi_exclaim" in by_rule


def test_phase3_symspell_no_false_positives_on_rich_prose(tmp_path: Path):
    db = JunoDatabase(tmp_path / "prose.db")
    engine = GrammarEngine(db)

    # Rich everyday, academic, technical, and literary prose should have ZERO spelling false positives
    clean_prose = (
        "Researchers carefully examined empirical measurements across coastal ecosystems, "
        "noting significant variations in salinity, temperature, and biological diversity. "
        "Meanwhile, architectural drawings illustrated balanced proportions and durable timber frames."
    )
    res = engine.check(clean_prose, dialect="en-US")
    assert res["used_ai"] is False
    assert res["counts"]["spelling"] == 0, f"Unexpected spelling flags: {[f['original'] for f in res['findings'] if f['category'] == 'spelling']}"

    # SymSpell delete-index ranks real typos accurately
    sym = SymSpellIndex()
    suggs = sym.suggest("accomodate")
    assert "accommodate" in suggs
    suggs2 = sym.suggest("algoritm")
    assert "algorithm" in suggs2


def test_phase3_viterbi_pos_tagger_and_pos_backed_grammar_rules(tmp_path: Path):
    tagger = ViterbiPOSTagger()
    tagged = tagger.tag_sentence("The quick researcher carefully analyzed the results.")
    tag_map = {t.lower: t.tag for t in tagged}
    assert tag_map["the"] == "DET"
    assert tag_map["quick"] == "ADJ"
    assert tag_map["carefully"] == "ADV"
    assert tag_map["analyzed"] == "VBD"
    assert tag_map["results"] == "NNS"

    db = JunoDatabase(tmp_path / "pos_gram.db")
    engine = GrammarEngine(db)

    # 1. Subject-verb agreement across prepositional phrases
    sva_sg = engine.check("The list of items are long. Each of the students were ready.", dialect="en-US")
    sva_rules = {f["rule_id"] for f in sva_sg["findings"]}
    assert "pos_sva_pp_singular" in sva_rules
    assert any(f["original"] == "are" and "is" in f["replacements"] for f in sva_sg["findings"])
    assert any(f["original"] == "were" and "was" in f["replacements"] for f in sva_sg["findings"])

    sva_pl = engine.check("The results of the experiment was surprising.", dialect="en-US")
    assert any(f["rule_id"] == "pos_sva_pp_plural" and "were" in f["replacements"] for f in sva_pl["findings"])

    # Partitive quantifiers ("A number of items are ready.") must NOT be false-flagged
    partitive = engine.check("A number of items are ready.", dialect="en-US")
    assert not any(f["rule_id"] == "pos_sva_pp_singular" for f in partitive["findings"])

    # 2. Tense consistency across coordinated verbs
    tense = engine.check("Yesterday she walked to the store and buys milk.", dialect="en-US")
    assert any(
        f["rule_id"] == "pos_tense_consistency"
        and f["original"] == "buys"
        and "bought" in f["replacements"]
        for f in tense["findings"]
    )

    # 3. Comma splice detection (and no false positive on dependent clause)
    splice = engine.check("She finished the report, he reviewed it.", dialect="en-US")
    assert any(f["rule_id"] == "pos_comma_splice" for f in splice["findings"])

    subord = engine.check("When she finished the report, he reviewed it.", dialect="en-US")
    assert not any(f["rule_id"] == "pos_comma_splice" for f in subord["findings"])

    # 4. Contextual POS-disambiguated homophones
    homophones = engine.check(
        "Its a clear day. The dog wagged it's tail. The affect was immediate. "
        "This will effect the schedule. Their going to arrive soon. This is more accurate then before.",
        dialect="en-US",
    )
    h_rules = {f["rule_id"] for f in homophones["findings"]}
    assert {
        "pos_homophone_its",
        "pos_homophone_it_is",
        "pos_homophone_affect_effect",
        "pos_homophone_effect_affect",
        "pos_homophone_their_theyre",
        "pos_homophone_then_than",
    }.issubset(h_rules)



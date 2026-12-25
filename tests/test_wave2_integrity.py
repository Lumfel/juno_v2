"""Wave 2 Regression Tests — SQLite, Accounting Ledger, Grammar, Translator, Piano & Audio/GPU Hygiene."""

from __future__ import annotations

import io
import sqlite3
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core.db import JunoDatabase
from backend.core.dictionary import OfflineDictionary
from backend.core.grammar import GrammarEngine
from backend.core.ledger import LedgerService, UndoManager
from backend.core.ledger_advanced import FX_SCALE, LedgerAdvancedService
from backend.core.ledger_automation import LedgerAutomationService, _parse_money_to_cents
from backend.core.ledger_excel import export_csv_bytes, export_excel_workbook_bytes
from backend.core.ledger_reports import LedgerReportsService
from backend.core.music_studio import parse_juno_sheet, render_sheet_to_wav_bytes
from backend.core.translator import OfflineTranslator
from backend.core.translator.japanese import kana_to_romaji


# ----------------------------------------------------------------------
# 1. SQLite, Accounting Ledger & Export Integrity (C-09..C-12, H-03, H-10..H-12)
# ----------------------------------------------------------------------
def test_c09_dictionary_closes_sqlite_connections_cleanly(tmp_path: Path):
    dict_path = tmp_path / "dict_close.db"
    od = OfflineDictionary(dict_path)
    for _ in range(15):
        od.lookup("water")
        od.search("water", lang="en")
        od.stats()
    od.add_entry(word="wave2test", definition="Temporary test word.", lang="en")
    # On Windows, an unclosed SQLite handle would block unlinking the DB file.
    dict_path.unlink()
    assert not dict_path.exists()


def test_c10_symmetric_negative_fx_rounding_and_splits_and_1to1_rate(tmp_path: Path):
    db = JunoDatabase(tmp_path / "fx.db")
    ledger = LedgerService(db, receipts_dir=tmp_path / "receipts")
    reports = LedgerReportsService(ledger)
    auto = LedgerAutomationService(db, ledger)
    adv = LedgerAdvancedService(db, ledger, reports, auto)

    # Fractional rate where floor division would diverge on negative amounts
    adv.set_fx_rate(from_currency="USD", to_currency="PHP", rate=58.125, effective_date="2026-01-01")
    pos, _ = adv.convert_cents(100, "USD", "PHP", as_of_date="2026-02-01")
    neg, _ = adv.convert_cents(-100, "USD", "PHP", as_of_date="2026-02-01")
    assert pos == 5813
    assert neg == -5813
    assert pos + neg == 0

    # Inverse rate honors effective_date <= as_of_date and rounds symmetrically
    adv.set_fx_rate(from_currency="PHP", to_currency="EUR", rate=0.016, effective_date="2026-01-01")
    adv.set_fx_rate(from_currency="PHP", to_currency="EUR", rate=0.020, effective_date="2026-06-01")
    inv_early_pos, _ = adv.convert_cents(100, "EUR", "PHP", as_of_date="2026-03-01")
    inv_early_neg, _ = adv.convert_cents(-100, "EUR", "PHP", as_of_date="2026-03-01")
    assert inv_early_pos == 6250
    assert inv_early_neg == -6250

    # Explicit 1:1 rate (USD -> PAB) must NOT be flagged as unmapped
    adv.set_fx_rate(from_currency="PAB", to_currency="PHP", rate_micros=FX_SCALE, effective_date="2026-01-01")
    ledger.record_entry(
        kind="income",
        amount_cents=5000,
        description="PAB income",
        currency="PAB",
        entry_date="2026-03-01",
    )
    # Multi-line split in USD should consolidate via splits
    ledger.record_split_entry(
        description="USD split",
        entry_date="2026-03-02",
        currency="USD",
        splits=[
            {"account_name": "Expense:Dining", "account_type": "expense", "category": "Dining", "signed_cents": 100},
            {"account_name": "Cash", "account_type": "asset", "category": "Cash", "signed_cents": -100},
        ],
    )
    summary = adv.consolidated_summary(base_currency="PHP")
    assert "PAB" not in summary["unmapped_currencies"]
    assert summary["total_income_base_cents"] == 5000
    assert summary["total_expense_base_cents"] == 5813


def test_c11_period_close_locks_reversals_undo_reconcile_receipts_and_strict_dates(tmp_path: Path):
    db = JunoDatabase(tmp_path / "lock.db")
    undo = UndoManager(db, receipts_dir=tmp_path / "receipts")
    ledger = LedgerService(db, undo, receipts_dir=tmp_path / "receipts")
    reports = LedgerReportsService(ledger)
    auto = LedgerAutomationService(db, ledger)
    adv = LedgerAdvancedService(db, ledger, reports, auto)

    # Strict YYYY-MM-DD validation rejects malformed or impossible calendar dates
    with pytest.raises(ValueError):
        ledger.record_entry(kind="expense", amount_cents=100, description="Bad date", entry_date="2026-02-30")
    with pytest.raises(ValueError):
        ledger.record_entry(kind="expense", amount_cents=100, description="Bad date", entry_date="2026-01-01-extra")

    e1 = ledger.record_entry(kind="expense", amount_cents=2500, description="Feb bill", entry_date="2026-02-15")
    undo_id = e1["undo_id"]

    # Lock February 2026
    adv.close_period(period_ym="2026-02")

    # Back-dated entry, reversal, undo, reconcile status, and receipt attachment must ALL be blocked
    with pytest.raises(ValueError, match="closed"):
        ledger.record_entry(kind="expense", amount_cents=500, description="Backdated", entry_date="2026-02-20")
    with pytest.raises(ValueError, match="closed"):
        ledger.reverse_entry(e1["id"])
    with pytest.raises(ValueError, match="closed"):
        undo.undo_by_id(undo_id)
    with pytest.raises(ValueError, match="closed"):
        ledger.set_reconcile_status(e1["id"], "cleared")
    from PIL import Image as PilImage

    png_buf = io.BytesIO()
    PilImage.new("RGB", (2, 2), (10, 20, 30)).save(png_buf, format="PNG")
    valid_png = png_buf.getvalue()
    with pytest.raises(ValueError, match="closed"):
        ledger.attach_receipt(e1["id"], valid_png, "bill.png")


def test_c12_monthly_trends_uses_true_calendar_month_end_for_february(tmp_path: Path):
    db = JunoDatabase(tmp_path / "trends.db")
    ledger = LedgerService(db, receipts_dir=tmp_path / "receipts")
    reports = LedgerReportsService(ledger)

    # Record income in Jan, then verify balance_sheet as of Feb doesn't silently fall back to today
    ledger.record_entry(kind="income", amount_cents=100_000, description="Jan pay", entry_date="2025-01-15")
    ledger.record_entry(kind="expense", amount_cents=40_000, description="Future spend", entry_date="2099-05-01")
    trends = reports.monthly_trends(months=12)
    assert len(trends["points"]) == 12
    # None of the past/current monthly points should include the year-2099 expense
    for pt in trends["points"]:
        assert pt["net_worth_cents"] == 100_000


def test_h03_spreadsheet_formula_injection_neutralized_in_csv_and_xlsx(tmp_path: Path):
    db = JunoDatabase(tmp_path / "csvinj.db")
    ledger = LedgerService(db, receipts_dir=tmp_path / "receipts")
    reports = LedgerReportsService(ledger)

    ledger.record_entry(
        kind="expense",
        amount_cents=1234,
        description='=HYPERLINK("http://evil.invalid","Click")',
        payee="@SUM(1+1)*cmd|' /C calc'!A0",
        category="+Groceries",
        tags="-urgent",
        entry_date="2026-04-05",
    )

    csv_bytes, _ = export_csv_bytes(ledger)
    csv_text = csv_bytes.decode("utf-8-sig")
    assert "'=HYPERLINK(" in csv_text
    assert "'@SUM(" in csv_text
    assert "'+Groceries" in csv_text
    assert "'-urgent" in csv_text

    xlsx_bytes, _ = export_excel_workbook_bytes(ledger, reports, date_from="2026-04-01", date_to="2026-04-30")
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        # Transactions sheet (sheet4.xml) must NOT contain <f>HYPERLINK formula nodes
        sheet_xmls = [zf.read(n).decode("utf-8", errors="ignore") for n in zf.namelist() if n.startswith("xl/worksheets/sheet")]
        joined_sheets = "\n".join(sheet_xmls)
        assert "<f>HYPERLINK" not in joined_sheets
        # Dashboard SUMIFS formulas include date-range criteria
        assert "&gt;=2026-04-01" in joined_sheets or ">=2026-04-01" in joined_sheets


def test_h10_h11_h12_fk_safe_undo_receipt_cleanup_and_atomic_import_recurring(tmp_path: Path):
    db = JunoDatabase(tmp_path / "atomic.db")
    undo = UndoManager(db, receipts_dir=tmp_path / "receipts")
    ledger = LedgerService(db, undo, receipts_dir=tmp_path / "receipts")
    auto = LedgerAutomationService(db, ledger)

    # 1. FK-safe Undo: undoing an entry that was reversed raises ValueError (not sqlite3.IntegrityError)
    e1 = ledger.record_entry(kind="expense", amount_cents=1000, description="Coffee", entry_date="2026-05-01")
    e1_undo_id = e1["undo_id"]
    rev = ledger.reverse_entry(e1["id"], reason="typo")
    with pytest.raises(ValueError, match="reversed"):
        undo.undo_by_id(e1_undo_id)
    # Undo reversal first -> succeeds, then undo original -> succeeds
    undo.undo_by_id(rev["undo_id"])
    undo.undo_by_id(e1_undo_id)
    assert ledger.get_entry(e1["id"]) is None

    # 2. Undoing a create with an attached receipt unlinks the receipt file from disk
    from PIL import Image as PilImage

    png_buf = io.BytesIO()
    PilImage.new("RGB", (2, 2), (10, 20, 30)).save(png_buf, format="PNG")
    valid_png = png_buf.getvalue()
    e2 = ledger.record_entry(kind="expense", amount_cents=500, description="Snack", entry_date="2026-05-02")
    e2_with_rec = ledger.attach_receipt(e2["id"], valid_png, "snack.png")
    rec_path = (tmp_path / "receipts") / e2_with_rec["receipt_filename"]
    assert rec_path.is_file()
    undo.undo_by_id(e2["undo_id"])
    assert not rec_path.exists()

    # 3. Exact Decimal parsing for money strings (no float drift)
    assert _parse_money_to_cents("19.99") == 1999
    assert _parse_money_to_cents("($1,234.56)") == -123456

    # 4. Concurrent bank-import commit posts each fingerprint exactly once
    rows = [
        {"entry_date": "2026-05-05", "description": "Salary Wire", "kind": "income", "amount_cents": 500_000, "account": "Bank"}
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: auto.commit_import(rows=rows), range(4)))
    assert sum(r["imported_count"] for r in results) == 1

    # 5. Concurrent post_due_recurring posts due bills exactly once
    auto.create_recurring(
        title="Internet Bill",
        kind="expense",
        amount_cents=150_000,
        frequency="monthly",
        next_due_date="2026-05-01",
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        rec_results = list(pool.map(lambda _: auto.post_due_recurring(as_of_date="2026-05-10"), range(4)))
    assert sum(r["posted_count"] for r in rec_results) == 1


# ----------------------------------------------------------------------
# 2. Grammar & 6-Language Translator Fixes (C-04, C-05, H-14, H-15)
# ----------------------------------------------------------------------
def test_c04_h14_grammar_utf16_emoji_offsets_redos_and_false_positives(tmp_path: Path):
    db = JunoDatabase(tmp_path / "gram_w2.db")
    od = OfflineDictionary(tmp_path / "dict_w2.db")
    eng = GrammarEngine(db, dictionary=od)

    # C-04: Emoji (non-BMP, 2 UTF-16 code units) before typo must yield exact UTF-16 offsets
    text = "🚀🎉 We recieved the package."
    res = eng.check(text, dialect="en-US")
    typo = next(f for f in res["findings"] if f["original"] == "recieved")
    utf16_bytes = text.encode("utf-16-le")
    # Slice the UTF-16 buffer using the returned offsets to confirm exact match with JS String.slice()
    sliced = utf16_bytes[typo["start"] * 2 : typo["end"] * 2].decode("utf-16-le")
    assert sliced == "recieved"
    # Verify offset accounts for 2 surrogate pairs (2 * 2 = 4) + " We " (4) = 8
    assert typo["start"] == 8
    assert typo["end"] == 16

    # H-14: Common irregular verbs like "I ate lunch." must NOT be flagged as Gen Z slang
    ate_res = eng.check("I ate lunch.", dialect="en-US", register="formal")
    assert ate_res["counts"]["total"] == 0

    # H-14: "humorous" is valid in both en-US and en-GB (no misspelled "humourous" suggestion)
    hum_gb = eng.check("That was a humorous story.", dialect="en-GB")
    assert not any(f["original"].lower() == "humorous" for f in hum_gb["findings"])

    # H-14: Proper nouns ("Pearl Harbor", "Mr. Gray") and acronyms ("ZIP") are not dialect-rewritten
    prop_text = "Mr. Gray visited Pearl Harbor and wrote down the ZIP code for the flat lift."
    prop_gb = eng.check(prop_text, dialect="en-GB")
    assert prop_gb["counts"]["dialect"] == 0
    conv_gb = eng.convert_dialect(prop_text, target_dialect="en-GB")
    assert conv_gb["converted_text"] == prop_text

    # H-14: No quadratic ReDoS on thousands of newlines or spaces
    evil = "\n" * 6000 + " " * 6000 + "A"
    t0 = time.perf_counter()
    eng.check(evil, dialect="en-US")
    assert (time.perf_counter() - t0) < 1.5


def test_c05_h15_translator_pivot_passthrough_and_language_fixes(tmp_path: Path):
    db = JunoDatabase(tmp_path / "tr_w2.db")
    tr = OfflineTranslator(db)

    # C-05: Unknown word [?] stays atomic across English-pivot legs (no broken `?` split)
    piv_unk = tr.translate("Kumakain ako ng quasarx", source_lang="tl", target_lang="fr")
    assert "quasarx[?]" in piv_unk.translated_text
    assert "quasarx[?][?]" not in piv_unk.translated_text

    # C-05: Numbers and emojis pass through cleanly instead of being silently deleted
    num_res = tr.translate("I eat 3 rice 🍚", source_lang="en", target_lang="tl")
    assert "3" in num_res.translated_text
    assert "🍚" in num_res.translated_text

    # H-15: Japanese negation preserved (`ja -> en`) and `I walk today` does not insert `を`
    ja_neg = tr.translate("私はご飯を食べません", source_lang="ja", target_lang="en")
    assert "do not eat" in ja_neg.translated_text.lower()
    ja_adv = tr.translate("I walk today", source_lang="en", target_lang="ja")
    assert "を" not in ja_adv.translated_text

    # H-15: kana_to_romaji suppresses raw trailing `っ` and maps `ゔ` -> `vu`
    assert "っ" not in kana_to_romaji("あっ")
    assert kana_to_romaji("ヴァ") == "va"
    assert kana_to_romaji("ゔ") == "vu"

    # H-15: Austronesian `mag-` + CV reduplication is future (`contemplative`), not progressive
    tl_fut = tr.translate("Magsusulat ako", source_lang="tl", target_lang="en")
    assert "will write" in tl_fut.translated_text.lower()
    # Hyphenated vowel-initial `nag-aaral`
    tl_study = tr.translate("Nag-aaral ako", source_lang="tl", target_lang="en")
    assert "am studying" in tl_study.translated_text.lower()
    # Stative verb `gusto` is not mangled into `Naggugusto`
    en_like = tr.translate("I like coffee", source_lang="en", target_lang="tl")
    assert "naggugusto" not in en_like.translated_text.lower()

    # H-15: Spanish `Tu casa` -> `Your house` (not `You house`) and `The water` -> `El agua`
    es_poss = tr.translate("Tu casa", source_lang="es", target_lang="en")
    assert es_poss.translated_text.lower() == "your house"
    es_water = tr.translate("The water", source_lang="en", target_lang="es")
    assert es_water.translated_text.lower() == "el agua"
    # Irregular FR past participle & ES preterite wired into analyzer
    es_pret = tr.translate("Yo vi casa", source_lang="es", target_lang="en")
    assert "saw" in es_pret.translated_text.lower()

    # H-15: Multi-sentence input translates each sentence cleanly
    multi = tr.translate("Good morning! I eat rice.", source_lang="en", target_lang="ja")
    assert "おはようございます" in multi.translated_text
    assert "食べます" in multi.translated_text


# ----------------------------------------------------------------------
# 3. Juno Piano, Audio, Mic & GPU/VRAM Hygiene (C-06..C-08, H-06..H-09)
# ----------------------------------------------------------------------
def test_c06_h09_music_studio_budgets_and_finite_validation(tmp_path: Path):
    # Exponential repeat bomb rejected cleanly with ValueError (HTTP 400, never OOM)
    bomb = "piano:\n" + "repeat 32 { " * 5 + "C4 " + "} " * 5
    with pytest.raises(ValueError):
        parse_juno_sheet(bomb)

    # Overflow/non-finite @bar and tempo rejected with ValueError
    with pytest.raises(ValueError):
        parse_juno_sheet("tempo 1e309\npiano: C4")
    with pytest.raises(ValueError):
        parse_juno_sheet("piano:\n@bar 1e309\nC4")
    with pytest.raises(ValueError):
        parse_juno_sheet("piano:\n@bar 9999\nC4")

    # FastAPI returns HTTP 400 (not 500) on invalid @bar / repeat bomb / non-finite mixer
    app = create_app(
        mode="web",
        db_path=tmp_path / "piano_w2.db",
        dictionary_db_path=tmp_path / "dict_p_w2.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)
    r_bar = client.post("/api/piano/parse", json={"sheet_code": "piano:\n@bar 1e309\nC4"})
    assert r_bar.status_code == 400
    r_bomb = client.post("/api/piano/export-wav", json={"sheet_code": bomb})
    assert r_bomb.status_code == 400

    # Normal sheet still renders valid WAV bytes cleanly
    wav_bytes, parsed = render_sheet_to_wav_bytes("tempo 100\npiano: C4:1 E4:1 G4:2")
    assert wav_bytes[:4] == b"RIFF"
    assert parsed["note_count"] == 3


def test_c07_c08_h06_h07_h08_frontend_audio_mic_gpu_hygiene_contracts():
    root = Path(__file__).resolve().parents[1] / "frontend" / "src"

    orch = (root / "lib" / "audio" / "OrchestraEngine.ts").read_text(encoding="utf-8")
    assert "activeSources" in orch
    assert "scoreGain" in orch
    assert "STALE_EVENT_THRESHOLD_S" in orch
    assert "MAX_VOICES_PER_TICK" in orch

    piano_view = (root / "components" / "PianoStudioView.svelte").read_text(encoding="utf-8")
    assert "let runSeq = 0" in piano_view
    assert "let unmounted = false" in piano_view

    rec = (root / "lib" / "audioRecorder.ts").read_text(encoding="utf-8")
    assert "private disposed = false" in rec
    assert "juno:pause-audio" in rec
    assert "juno:shutdown-audio" in rec
    assert "this.processor.onaudioprocess = null" in rec

    chat = (root / "components" / "ChatView.svelte").read_text(encoding="utf-8")
    assert "recorder?.dispose()" in chat

    gallery = (root / "lib" / "gallery" / "GalleryEngine.ts").read_text(encoding="utf-8")
    assert "this.renderer.forceContextLoss()" in gallery

    twinkle = (root / "lib" / "audio" / "TwinkleCanvas.ts").read_text(encoding="utf-8")
    assert "visibilitychange" in twinkle
    assert "popouts.length > 0 || rings.length > 0" in twinkle or "stars.length > 0 || rings.length > 0" in twinkle

"""Wave 3 Final Polish Regression Tests (H-16, H-17, H-18, H-19)."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

from docx import Document as DocxDocument
from pptx import Presentation

from backend.core import (
    DecksService,
    DocumentsService,
    JunoDatabase,
    StudyService,
    compute_sm2,
    parse_cloze,
)
from backend.core.decks import JUNO_THEME_PALETTES, _rgb_luminance
from backend.core.documents import _parse_hex_or_rgb
from backend.core.study import MAX_SM2_INTERVAL_DAYS

ROOT = Path(__file__).resolve().parent.parent


# ----------------------------------------------------------------------
# 1. H-16 — Juno Word: DPI alignment, .docx/.md fidelity, <span>/<figcaption>/colors
# ----------------------------------------------------------------------
def test_h16_word_docx_and_markdown_export_import_fidelity(tmp_path: Path):
    # 3-digit hex and rgba() color parsing
    assert _parse_hex_or_rgb("#f0a") == (255, 0, 170)
    assert _parse_hex_or_rgb("rgba(16, 32, 48, 0.85)") == (16, 32, 48)
    assert _parse_hex_or_rgb("rgb(255, 128, 0)") == (255, 128, 0)

    db = JunoDatabase(tmp_path / "h16_word.db")
    docs = DocumentsService(db, media_dir=tmp_path / "media", gallery_dir=tmp_path / "gallery")

    rich_html = (
        '<p><span style="font-weight: 700; font-style: italic; text-decoration: underline; color: #f0a;">Styled Span</span>'
        ' and <span style="color: rgba(10, 20, 30, 0.8);">RGBA</span></p>'
        '<figure><figcaption>Figure 1: Caption Text</figcaption></figure>'
        '<hr class="juno-page-break" data-page-break="true" />'
        '<p>Page Two Body<sup class="fn-ref" data-fn="Footnote verification text.">[1]</sup></p>'
    )
    created = docs.create_document(
        title="Wave3 Fidelity Spec",
        content_html=rich_html,
        page_size="legal",
        margins="narrow",
        orientation="landscape",
        line_spacing="1.5",
    )
    doc_id = int(created["id"])

    # Export .docx and inspect OOXML fidelity
    docx_bytes, filename = docs.export_docx_bytes(doc_id)
    assert filename.endswith(".docx")
    exported = DocxDocument(io.BytesIO(docx_bytes))

    # Check line_spacing applied to exported paragraphs
    body_paras = [p for p in exported.paragraphs if p.text.strip()]
    assert any(p.paragraph_format.line_spacing == 1.5 for p in body_paras)

    # Check inline <span> bold/italic/underline + #f0a color preserved on run
    styled_runs = [r for p in exported.paragraphs for r in p.runs if "Styled Span" in r.text]
    assert styled_runs
    assert styled_runs[0].bold is True
    assert styled_runs[0].italic is True
    assert styled_runs[0].underline is True
    assert styled_runs[0].font.color.rgb is not None
    assert str(styled_runs[0].font.color.rgb).upper() == "FF00AA"

    # Check figcaption flushed as separate italic paragraph
    cap_paras = [p for p in exported.paragraphs if "Figure 1: Caption Text" in p.text]
    assert cap_paras
    assert any(r.italic for r in cap_paras[0].runs if r.text.strip())

    # Round-trip .docx import preserves page size, orientation, margins, and page breaks
    imported = docs.import_docx_bytes(docx_bytes, filename="roundtrip.docx")
    assert imported["page_size"] == "legal"
    assert imported["orientation"] == "landscape"
    assert imported["margins"] == "narrow"
    assert 'data-page-break="true"' in imported["content_html"]

    # Markdown export preserves page break marker and footnotes
    md_bytes, md_name = docs.export_markdown_bytes(doc_id)
    assert md_name.endswith(".md")
    md_text = md_bytes.decode("utf-8")
    assert "<!-- pagebreak -->" in md_text
    assert "[^1]: Footnote verification text." in md_text

    # Frontend Word DPI & dynamic ruler assertions
    word_src = (ROOT / "frontend" / "src" / "components" / "DocumentStudioView.svelte").read_text(encoding="utf-8")
    assert "const SCREEN_DPI = 96;" in word_src
    assert "rulerInches" in word_src
    assert "usableWidthIn" in word_src


# ----------------------------------------------------------------------
# 2. H-16 — Juno Slides: match_juno theme binding, .pptx import, exact-span proofread, negative charts
# ----------------------------------------------------------------------
def test_h16_slides_match_juno_export_and_pptx_import_fidelity(tmp_path: Path):
    db = JunoDatabase(tmp_path / "h16_slides.db")
    db.set_setting("theme", "sill")  # Window Sill light theme (#9EB4CC)
    decks = DecksService(db, media_dir=tmp_path / "media", gallery_dir=tmp_path / "gallery")

    deck = decks.create_deck(title="Match Sill Deck", theme_preset="match_juno")
    deck_id = int(deck["id"])
    slides = [
        {
            "id": "s1",
            "layout": "blank",
            "transition": "fade",
            "notes": "Speak clearly about Q1.",
            "elements": [
                {
                    "id": "t1",
                    "kind": "text",
                    "role": "heading",
                    "x": 8,
                    "y": 8,
                    "w": 84,
                    "h": 14,
                    "text": "Window Sill Theme Check",
                    "font_size": 30,
                },
                {
                    "id": "sh1",
                    "kind": "shape",
                    "x": 8,
                    "y": 26,
                    "w": 26,
                    "h": 18,
                    "shape_kind": "rounded",
                    "fill": "#164E82",
                    "stroke": "#102033",
                    "text": "Callout Box",
                },
                {
                    "id": "ch1",
                    "kind": "chart",
                    "x": 40,
                    "y": 26,
                    "w": 52,
                    "h": 54,
                    "chart_type": "line",
                    "chart_title": "Net Variance",
                    "chart_labels": ["Q1", "Q2", "Q3"],
                    "chart_values": [12, -5, 18],
                },
            ],
        }
    ]
    decks.update_deck(deck_id, slides=slides, theme_preset="match_juno")

    pptx_bytes, fname = decks.export_pptx_bytes(deck_id)
    assert fname.endswith(".pptx")
    prs = Presentation(io.BytesIO(pptx_bytes))
    assert len(prs.slides) == 1
    bg_rgb = prs.slides[0].background.fill.fore_color.rgb
    assert str(bg_rgb).upper() == JUNO_THEME_PALETTES["sill"]["bg"].lstrip("#").upper()

    # Now switch active Juno theme to dark (`mirage` #0B0B0D) and re-export + re-import
    db.set_setting("theme", "mirage")
    dark_bytes, _ = decks.export_pptx_bytes(deck_id)
    dark_prs = Presentation(io.BytesIO(dark_bytes))
    assert str(dark_prs.slides[0].background.fill.fore_color.rgb).upper() == "0B0B0D"

    imported_dark = decks.import_pptx_bytes(dark_bytes, filename="dark_roundtrip.pptx")
    assert imported_dark["theme_preset"] == "juno_night"
    imp_els = imported_dark["slides"][0]["elements"]
    assert any(el["kind"] == "chart" and el["chart_type"] == "line" for el in imp_els)
    assert any(el["kind"] == "shape" for el in imp_els)
    assert imported_dark["slides"][0]["background"]["color"].upper() == "#0B0B0D"

    # Luminance helper sanity check
    assert _rgb_luminance((255, 255, 255)) > 0.9
    assert _rgb_luminance((11, 11, 13)) < 0.1

    # Frontend Slides exact-span proofread, hidden-slide skip, negative charts & header contrast
    slides_src = (ROOT / "frontend" / "src" / "components" / "SlidesStudioView.svelte").read_text(encoding="utf-8")
    assert "findingTargetMap" in slides_src
    assert "el.text.indexOf(" not in slides_src
    assert "findNextVisibleSlideIdx" in slides_src

    canvas_src = (ROOT / "frontend" / "src" / "components" / "SlideCanvas.svelte").read_text(encoding="utf-8")
    assert "contrastInkForHex" in canvas_src
    assert "zeroY" in canvas_src


# ----------------------------------------------------------------------
# 3. H-17 — Juno Study: Cloze colons, multi-index cycle, SM-2 cap/re-queue, local streaks
# ----------------------------------------------------------------------
def test_h17_study_cloze_colons_sm2_requeue_and_local_streaks(tmp_path: Path):
    # Cloze with colons inside answer + optional ::hint
    c_ratio = parse_cloze("The aspect ratio is {{c1::3:2}} in photography.")
    assert c_ratio["has_cloze"] is True
    assert c_ratio["targets"] == ["3:2"]
    assert c_ratio["prompt"] == "The aspect ratio is […] in photography."
    assert c_ratio["answer"] == "The aspect ratio is 3:2 in photography."

    c_time_hint = parse_cloze("Meet at {{c1::14:30::afternoon}} sharp.")
    assert c_time_hint["has_cloze"] is True
    assert c_time_hint["targets"] == ["14:30"]
    assert c_time_hint["prompt"] == "Meet at [afternoon] sharp."
    assert c_time_hint["answer"] == "Meet at 14:30 sharp."

    # SM-2 interval cap & Z-standardized timestamps
    capped = compute_sm2(
        rating="easy",
        ease_factor=3.0,
        interval_days=30000,
        repetitions=20,
        now_dt=datetime(2026, 5, 1, 12, 0, 0, tzinfo=timezone.utc),
    )
    assert capped["interval_days"] == MAX_SM2_INTERVAL_DAYS
    assert capped["next_review_at"].endswith("Z")

    # End-to-end StudyService: Again re-queue + multi-index cloze cycling + local timezone streak
    db = JunoDatabase(tmp_path / "h17_study.db")
    study = StudyService(db, gallery_dir=tmp_path / "gallery")
    deck = study.create_deck(name="Physics")
    card = study.create_card(
        deck_id=int(deck["id"]),
        front="",
        back="",
        cloze_text="{{c1::Force}} equals {{c2::mass}} times acceleration.",
    )
    card_id = int(card["id"])
    assert card["cloze_parsed"]["targets"] == ["Force"]

    # Rating "again" keeps card due in active session (is_learning_due = True)
    res_again = study.review_card(card_id, "again")
    assert res_again["card"]["is_due"] is True
    assert res_again["card"]["is_learning_due"] is True
    assert res_again["card"]["next_review_at"].endswith("Z")
    due_list = study.list_cards(deck_id=int(deck["id"]), due_only=True)
    assert any(int(c["id"]) == card_id for c in due_list)

    # Rating "good" advances repetitions to 1 -> cycles multi-index cloze to c2 ("mass")
    res_good = study.review_card(card_id, "good")
    assert res_good["card"]["repetitions"] == 1
    assert res_good["card"]["cloze_parsed"]["targets"] == ["mass"]

    # Local-timezone streak test:
    # Insert reviews at 2026-05-01T16:30:00Z (= 2026-05-02 00:30 UTC+8)
    # and 2026-04-30T17:00:00Z (= 2026-05-01 01:00 UTC+8)
    with db.transaction(immediate=True) as conn:
        conn.execute("DELETE FROM study_reviews")
        conn.execute(
            """
            INSERT INTO study_reviews (card_id, deck_id, rating, quality, prev_interval, new_interval, prev_ease, new_ease, reviewed_at)
            VALUES
                (?, ?, 'good', 4, 0, 1, 2.5, 2.5, '2026-04-30T17:00:00Z'),
                (?, ?, 'good', 4, 1, 6, 2.5, 2.5, '2026-05-01T16:30:00Z')
            """,
            (card_id, int(deck["id"]), card_id, int(deck["id"])),
        )

    tz_plus8 = timezone(timedelta(hours=8))
    stats_plus8 = study.get_stats(now_local=datetime(2026, 5, 2, 9, 0, 0, tzinfo=tz_plus8))
    assert stats_plus8["reviewed_today"] == 1
    assert stats_plus8["streak_days"] == 2
    assert stats_plus8["history_7d"][-1]["date"] == "2026-05-02"
    assert stats_plus8["history_7d"][-1]["count"] == 1

    # Frontend StudyView tracks intra-session lapsed cards
    study_src = (ROOT / "frontend" / "src" / "components" / "StudyView.svelte").read_text(encoding="utf-8")
    assert "sessionLapsedIds" in study_src


# ----------------------------------------------------------------------
# 4. H-18 & H-19 — Print Stylesheet & 10-Theme Contrast Tokens
# ----------------------------------------------------------------------
def test_h18_h19_print_css_and_theme_contrast_fixes():
    app_css = (ROOT / "frontend" / "src" / "app.css").read_text(encoding="utf-8")

    # H-18: @media print hides actual Juno v2 chrome & canvases and resets main shell
    print_idx = app_css.index("@media print")
    print_block = app_css[print_idx:]
    for selector in ("#ambientCanvas", "#particleStage", ".pc-titlebar", ".pc-rail", ".mobile-subnav", ".pc-statusbar", ".pc-shell-main"):
        assert selector in print_block, f"Missing {selector} in @media print"

    # H-19: Light-mode semantic & modal tokens defined under html[data-scheme='light']
    light_idx = app_css.index("html[data-scheme='light']")
    light_block = app_css[light_idx : light_idx + 1200]
    for token in ("--warn:", "--danger:", "--danger-soft:", "--ok:", "--transfer:", "--info:", "--modal-backdrop:", "--modal-surface:"):
        assert token in light_block, f"Missing {token} in light theme block"

    # H-19: Component-specific contrast fixes
    word_src = (ROOT / "frontend" / "src" / "components" / "DocumentStudioView.svelte").read_text(encoding="utf-8")
    assert ".paper-sheet.paper-dark" in word_src
    assert "color: #e8f0fb;" in word_src

    ledger_src = (ROOT / "frontend" / "src" / "components" / "LedgerStudioView.svelte").read_text(encoding="utf-8")
    assert "var(--ok" in ledger_src
    assert "var(--danger" in ledger_src
    assert "var(--modal-surface" in ledger_src

    piano_src = (ROOT / "frontend" / "src" / "components" / "PianoStudioView.svelte").read_text(encoding="utf-8")
    assert "color: var(--brand-ink);" in piano_src
    assert "color: #0f172a;" in piano_src
    assert "color: #e2e8f0;" in piano_src

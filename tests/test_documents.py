"""Unit & FastAPI integration tests for Phase 6 Juno Word (`documents` + offline `.docx` I/O)."""

import io
from pathlib import Path

from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core import DocumentsService, JunoDatabase


def test_documents_crud_and_docx_roundtrip(tmp_path: Path):
    db = JunoDatabase(tmp_path / "word.db")
    svc = DocumentsService(db)

    rich_html = (
        "<h1>Project Overview</h1>"
        "<p>This is <strong>bold</strong>, <em>italic</em>, and <u>underlined</u> text.</p>"
        "<ul><li>First bullet item</li><li>Second bullet item</li></ul>"
    )
    created = svc.create_document(title="Field Notes", content_html=rich_html, dialect="en-GB")
    assert created["id"] > 0
    assert created["title"] == "Field Notes"
    assert created["dialect"] == "en-GB"
    assert created["word_count"] >= 12

    # Export to real .docx binary and verify OOXML structure via python-docx
    docx_bytes, filename = svc.export_docx_bytes(created["id"])
    assert filename == "Field Notes.docx"
    assert docx_bytes[:2] == b"PK"  # Valid OOXML zip archive

    parsed = DocxDocument(io.BytesIO(docx_bytes))
    texts = [p.text for p in parsed.paragraphs if p.text.strip()]
    assert "Project Overview" in texts
    assert any("bold" in t and "italic" in t for t in texts)
    assert "First bullet item" in texts

    # Round-trip import back into SQLite
    imported = svc.import_docx_bytes(docx_bytes, filename="Imported Notes.docx", dialect="en-US")
    assert imported["title"] == "Imported Notes"
    assert "<h1>Project Overview</h1>" in imported["content_html"]
    assert "<strong>bold</strong>" in imported["content_html"]
    assert "<em>italic</em>" in imported["content_html"]
    assert "<u>underlined</u>" in imported["content_html"]
    assert "<li>First bullet item</li>" in imported["content_html"]

    # Update & delete
    updated = svc.update_document(created["id"], title="Updated Notes", ignored_rules=["spell_typo::teh"])
    assert updated is not None
    assert updated["title"] == "Updated Notes"
    assert updated["ignored_rules"] == ["spell_typo::teh"]
    assert svc.delete_document(created["id"]) is True
    assert svc.get_document(created["id"]) is None


def test_documents_fastapi_endpoints_and_invalid_docx_rejection(tmp_path: Path):
    app = create_app(mode="web", db_path=tmp_path / "api_word.db", music_dir=tmp_path / "music")
    client = TestClient(app)

    r_create = client.post(
        "/api/documents",
        json={
            "title": "Quarterly Memo",
            "content_html": "<h2>Summary</h2><p>We will organise our colour palette.</p>",
            "dialect": "en-US",
        },
    )
    assert r_create.status_code == 201
    doc_id = r_create.json()["document"]["id"]

    r_list = client.get("/api/documents")
    assert r_list.status_code == 200
    assert len(r_list.json()["documents"]) == 1

    # Export .docx via HTTP
    r_exp = client.get(f"/api/documents/{doc_id}/export")
    assert r_exp.status_code == 200
    assert "wordprocessingml.document" in r_exp.headers["content-type"]
    assert r_exp.content[:2] == b"PK"

    # Re-import exported .docx via multipart upload
    r_imp = client.post(
        "/api/documents/import",
        files={
            "file": (
                "memo_roundtrip.docx",
                r_exp.content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"dialect": "en-GB"},
    )
    assert r_imp.status_code == 201
    imp_doc = r_imp.json()["document"]
    assert imp_doc["title"] == "memo_roundtrip"
    assert imp_doc["dialect"] == "en-GB"
    assert "Summary" in imp_doc["plain_text"]

    # Reject non-DOCX garbage safely
    r_bad = client.post(
        "/api/documents/import",
        files={"file": ("broken.docx", b"not-a-docx-file", "application/octet-stream")},
    )
    assert r_bad.status_code == 400


def test_word_pro_tables_images_layout_versions_and_multiformat(tmp_path: Path):
    """Overhaul Phase B: tables, embedded media images, page setup, templates, versions, MD/HTML export & import."""
    from PIL import Image

    media_dir = tmp_path / "media"
    gallery_dir = tmp_path / "gallery"
    app = create_app(
        mode="web",
        db_path=tmp_path / "word_pro.db",
        music_dir=tmp_path / "music",
        gallery_dir=gallery_dir,
        media_dir=media_dir,
    )
    client = TestClient(app)

    # 1. Built-in templates catalog
    r_tpl = client.get("/api/documents/templates")
    assert r_tpl.status_code == 200
    templates = r_tpl.json()["templates"]
    assert len(templates) >= 6
    assert any(t["id"] == "academic" for t in templates)

    # 2. Upload local media image (stored on disk in media/, never SQLite blob)
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), color=(240, 120, 40)).save(buf, format="PNG")
    png_bytes = buf.getvalue()

    r_media = client.post(
        "/api/documents/media",
        files={"file": ("chart.png", png_bytes, "image/png")},
    )
    assert r_media.status_code == 201
    media_info = r_media.json()["media"]
    assert media_info["url"].startswith("/media/")
    assert media_info["width"] == 64
    assert (media_dir / media_info["filename"]).is_file()

    # Verify static /media/{filename} serves the uploaded image
    r_static = client.get(media_info["url"])
    assert r_static.status_code == 200
    assert r_static.content[:8] == b"\x89PNG\r\n\x1a\n"

    # Reject invalid image bytes safely
    r_bad_img = client.post(
        "/api/documents/media",
        files={"file": ("bad.png", b"not-an-image", "image/png")},
    )
    assert r_bad_img.status_code == 400

    # 3. Create Word Pro document with table, embedded image, strikethrough, alignment, A4/landscape, header/footer
    rich_html = (
        "<h1>Executive Brief</h1>"
        "<p style='text-align:center;'><s>Legacy</s> <strong>Modern</strong> H<sub>2</sub>O &amp; E=mc<sup>2</sup></p>"
        "<table><thead><tr><th>Item</th><th>Status</th></tr></thead>"
        "<tbody><tr><td>Tables</td><td>Done</td></tr><tr><td>Media</td><td>Ready</td></tr></tbody></table>"
        f"<figure class='doc-figure'><img src='{media_info['url']}' alt='Chart' /><figcaption>Q4 Chart</figcaption></figure>"
        "<blockquote>Key takeaway callout.</blockquote>"
    )
    r_doc = client.post(
        "/api/documents",
        json={
            "title": "Board Report",
            "content_html": rich_html,
            "dialect": "en-US",
            "page_size": "a4",
            "margins": "narrow",
            "orientation": "landscape",
            "paper_style": "print_white",
            "header_text": "Confidential Draft",
            "footer_text": "Juno Word Pro",
            "line_spacing": "1.15",
        },
    )
    assert r_doc.status_code == 201
    doc = r_doc.json()["document"]
    doc_id = doc["id"]
    assert doc["orientation"] == "landscape"
    assert doc["margins"] == "narrow"
    assert doc["header_text"] == "Confidential Draft"

    # 4. Export .docx -> inspect OOXML tables, embedded picture, landscape dimensions, and header/footer
    r_docx = client.get(f"/api/documents/{doc_id}/export?format=docx")
    assert r_docx.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_docx.content))
    assert len(parsed.tables) == 1
    assert parsed.tables[0].cell(0, 0).text == "Item"
    assert parsed.tables[0].cell(1, 0).text == "Tables"
    assert len(parsed.inline_shapes) == 1
    assert parsed.sections[0].page_width > parsed.sections[0].page_height  # Landscape
    assert "Confidential Draft" in parsed.sections[0].header.paragraphs[0].text
    assert "Juno Word Pro" in parsed.sections[0].footer.paragraphs[0].text

    # Re-import that .docx and ensure the table survives round-trip
    r_rt = client.post(
        "/api/documents/import",
        files={
            "file": (
                "board_roundtrip.docx",
                r_docx.content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert r_rt.status_code == 201
    rt_doc = r_rt.json()["document"]
    assert "<table>" in rt_doc["content_html"]
    assert "Tables" in rt_doc["content_html"]

    # 5. Export Markdown (.md) and standalone HTML (.html)
    r_md = client.get(f"/api/documents/{doc_id}/export?format=md")
    assert r_md.status_code == 200
    md_text = r_md.text
    assert "# Executive Brief" in md_text
    assert "| Item | Status |" in md_text

    r_html = client.get(f"/api/documents/{doc_id}/export?format=html")
    assert r_html.status_code == 200
    assert "<!doctype html>" in r_html.text.lower()
    assert "<table>" in r_html.text

    # Import Markdown & plain text files
    r_imp_md = client.post(
        "/api/documents/import",
        files={"file": ("notes.md", b"# Hello World\n\n- Bullet one\n- **Bold** two\n", "text/markdown")},
    )
    assert r_imp_md.status_code == 201
    assert "<h1>Hello World</h1>" in r_imp_md.json()["document"]["content_html"]

    r_imp_txt = client.post(
        "/api/documents/import",
        files={"file": ("plain.txt", b"Line one.\n\nLine two.", "text/plain")},
    )
    assert r_imp_txt.status_code == 201
    assert "<p>Line one.</p>" in r_imp_txt.json()["document"]["content_html"]

    # 6. Version History: Save checkpoint, mutate document, restore checkpoint cleanly
    r_v1 = client.post(f"/api/documents/{doc_id}/versions", json={"label": "Before Revision"})
    assert r_v1.status_code == 201
    vid = r_v1.json()["version"]["id"]

    r_patch = client.patch(
        f"/api/documents/{doc_id}",
        json={"title": "Board Report v2", "content_html": "<p>Overwritten draft.</p>"},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["document"]["title"] == "Board Report v2"

    r_restore = client.post(f"/api/documents/{doc_id}/versions/{vid}/restore")
    assert r_restore.status_code == 200
    restored = r_restore.json()["document"]
    assert restored["title"] == "Board Report"
    assert "Executive Brief" in restored["content_html"]

    r_vlist = client.get(f"/api/documents/{doc_id}/versions")
    assert r_vlist.status_code == 200
    # Original checkpoint + auto-backup before restore = at least 2 versions
    assert len(r_vlist.json()["versions"]) >= 2


def test_word_pro_phase_d2_comments_goal_footnotes_checklists_and_docx_fidelity(tmp_path: Path):
    """Phase D2: comments, word_goal, font-family/size/highlight, image width %, checklists, & footnotes in .docx."""
    from PIL import Image

    media_dir = tmp_path / "media"
    app = create_app(
        mode="web",
        db_path=tmp_path / "word_d2.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=media_dir,
    )
    client = TestClient(app)

    # Upload an image to verify scaled width_pct in .docx
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), color=(30, 144, 255)).save(buf, format="PNG")
    r_m = client.post("/api/documents/media", files={"file": ("fig.png", buf.getvalue(), "image/png")})
    assert r_m.status_code == 201
    media_url = r_m.json()["media"]["url"]

    rich_html = (
        "<p><span style=\"font-family: Georgia, serif; font-size: 18pt; background-color: #fef08a;\">Highlighted Georgia</span>"
        "<sup class=\"doc-fn\" data-fn=\"Official 2026 citation\">1</sup></p>"
        "<ul class=\"doc-checklist\">"
        "<li><input type=\"checkbox\" checked=\"checked\" />Completed item</li>"
        "<li><input type=\"checkbox\" />Pending item</li>"
        "</ul>"
        f"<figure class=\"doc-figure\" data-align=\"right\"><img src=\"{media_url}\" data-w=\"50\" alt=\"Diagram\" /></figure>"
    )
    r_c = client.post(
        "/api/documents",
        json={
            "title": "D2 Fidelity Paper",
            "content_html": rich_html,
            "word_goal": 1500,
            "comments": [
                {"id": "c1", "quote": "Highlighted Georgia", "text": "Double check citation", "resolved": False, "created_at": "10:00"}
            ],
        },
    )
    assert r_c.status_code == 201
    doc = r_c.json()["document"]
    assert doc["word_goal"] == 1500
    assert len(doc["comments"]) == 1
    assert doc["comments"][0]["text"] == "Double check citation"

    # Export to .docx and inspect OOXML runs, checklist symbols, image width, & footnotes section
    r_exp = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    assert r_exp.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_exp.content))
    all_text = "\n".join(p.text for p in parsed.paragraphs)
    assert "Highlighted Georgia" in all_text
    assert "☑ Completed item" in all_text
    assert "☐ Pending item" in all_text
    assert "Footnotes" in all_text
    assert "1. Official 2026 citation" in all_text

    # Verify font family, font size (18pt), and highlight color survived into python-docx run
    styled_run = next(
        run for p in parsed.paragraphs for run in p.runs if "Highlighted Georgia" in run.text
    )
    assert styled_run.font.name == "Georgia"
    assert styled_run.font.size is not None and round(styled_run.font.size.pt) == 18
    assert styled_run.font.highlight_color is not None
    assert len(parsed.inline_shapes) == 1


def test_phase6_multipage_custom_margins_indents_storyboard_and_flashcards(tmp_path: Path):
    """Phase 6: A4/Letter/Legal/A5/B5, custom margins, ruler indents, manual page breaks, Storyboard, & Flashcards."""
    app = create_app(
        mode="web",
        db_path=tmp_path / "word_p6.db",
        dictionary_db_path=tmp_path / "dict_p6.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    r_create = client.post(
        "/api/documents",
        json={
            "title": "Novel Draft",
            "page_size": "legal",
            "margins": "custom",
            "custom_margins": {"top_in": 0.75, "bottom_in": 0.75, "left_in": 1.25, "right_in": 0.8},
            "indents": {"first_line_in": 0.5, "hanging_in": 0.0, "left_in": 0.25, "right_in": 0.2},
            "storyboard": {
                "scenes": [
                    {
                        "id": "sc1",
                        "title": "Opening Hook",
                        "summary": "Cracked pocket watch on the desk.",
                        "section_anchor": "Chapter 1",
                        "anticipation": 7,
                        "beat_done": True,
                        "foreshadowing": "Watch stops at 11:58",
                        "payoff_done": False,
                        "word_target": 500,
                    }
                ]
            },
            "content_html": "<h1>Chapter 1</h1><p>Page one opening paragraph.</p><hr class=\"juno-page-break\" data-page-break=\"true\" /><p>Page two continuation.</p>",
        },
    )
    assert r_create.status_code == 201
    doc = r_create.json()["document"]
    assert doc["page_size"] == "legal"
    assert doc["margins"] == "custom"
    assert abs(doc["custom_margins"]["left_in"] - 1.25) < 0.01
    assert abs(doc["indents"]["first_line_in"] - 0.5) < 0.01
    assert len(doc["storyboard"]["scenes"]) == 1
    assert doc["storyboard"]["scenes"][0]["anticipation"] == 7

    # Export .docx and verify Legal page height (14"), custom margins, ruler indents, & real page break
    r_exp = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    assert r_exp.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_exp.content))
    sec = parsed.sections[0]
    assert abs(sec.page_height.inches - 14.0) < 0.05
    assert abs(sec.left_margin.inches - 1.25) < 0.05

    body_p = next(p for p in parsed.paragraphs if "Page one opening" in p.text)
    assert body_p.paragraph_format.first_line_indent is not None
    assert abs(body_p.paragraph_format.first_line_indent.inches - 0.5) < 0.05
    assert body_p.paragraph_format.left_indent is not None
    assert abs(body_p.paragraph_format.left_indent.inches - 0.25) < 0.05
    # Verify genuine OOXML page break element exists in exported document XML
    assert 'w:type="page"' in parsed.element.body.xml

    # Test A5 + Hanging Indent (.docx negative first_line_indent)
    r_patch = client.patch(
        f"/api/documents/{doc['id']}",
        json={"page_size": "a5", "indents": {"first_line_in": 0.0, "hanging_in": 0.4, "left_in": 0.1, "right_in": 0.0}},
    )
    assert r_patch.status_code == 200
    r_exp2 = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    parsed2 = DocxDocument(io.BytesIO(r_exp2.content))
    assert abs(parsed2.sections[0].page_width.inches - 5.83) < 0.05
    hang_p = next(p for p in parsed2.paragraphs if "Page one opening" in p.text)
    assert hang_p.paragraph_format.first_line_indent is not None
    assert abs(hang_p.paragraph_format.first_line_indent.inches - (-0.4)) < 0.05

    # Test 1-click Send to Flashcards into SQLite `study_decks`/`study_cards`
    r_fc = client.post(
        "/api/documents/send-to-flashcards",
        json={"front": "serendipity (EN)", "back": "Fortunate discovery made by chance.", "tags": "en, literary"},
    )
    assert r_fc.status_code == 201
    assert r_fc.json()["card"]["front"] == "serendipity (EN)"
    assert r_fc.json()["deck_name"] == "Word & Dictionary"


def test_storyboard_character_profiles_and_act_groups_persist(tmp_path: Path):
    """Phase 2 Storyboard Writer Upgrades: Character Role/Arc/Traits + Act/Chapter group frames persist in SQLite."""
    db = JunoDatabase(tmp_path / "sb_p2.db")
    svc = DocumentsService(db)
    created = svc.create_document(
        title="Trilogy Outline",
        content_html="<h1>Act I</h1><p>Elena met Marcus by the harbor. Elena smiled.</p>",
        storyboard={
            "scenes": [
                {
                    "id": "ch_elena",
                    "title": "Elena",
                    "node_type": "character",
                    "summary": "Harbor cartographer searching for the lost beacon.",
                    "char_role": "Protagonist",
                    "char_arc": "Guarded -> Trusting",
                    "char_traits": "observant, stubborn, kind",
                    "x": 120,
                    "y": 140,
                }
            ],
            "groups": [
                {
                    "id": "grp_act1",
                    "title": "Act I",
                    "x": 60,
                    "y": 80,
                    "w": 720,
                    "h": 480,
                    "color": "#6366F1",
                }
            ],
            "edges": [],
            "viewport": {"x": 0, "y": 0, "zoom": 1.0},
        },
    )
    loaded = svc.get_document(created["id"])
    assert loaded is not None
    sb = loaded["storyboard"]
    assert len(sb["scenes"]) == 1
    assert sb["scenes"][0]["node_type"] == "character"
    assert sb["scenes"][0]["char_role"] == "Protagonist"
    assert sb["scenes"][0]["char_arc"] == "Guarded -> Trusting"
    assert sb["scenes"][0]["char_traits"] == "observant, stubborn, kind"
    assert len(sb["groups"]) == 1
    assert sb["groups"][0]["title"] == "Act I"
    assert sb["groups"][0]["w"] == 720.0
    assert sb["groups"][0]["color"] == "#6366F1"


def test_word_header_footer_full_parity_and_docx_export(tmp_path: Path):
    """MS Word parity: 3-column header/footer, Different First Page, Odd/Even, distances, & OOXML PAGE fields."""
    app = create_app(
        mode="web",
        db_path=tmp_path / "hf_parity.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    hf_payload = {
        "header_left": "{title}",
        "header_center": "Draft Review",
        "header_right": "{date}",
        "footer_left": "Confidential",
        "footer_center": "",
        "footer_right": "Page {page} of {pages}",
        "first_header_left": "Cover Header",
        "first_footer_center": "First Page Footer",
        "even_header_left": "Even Running Head",
        "even_footer_left": "Even Footer",
        "different_first_page": True,
        "different_odd_even": True,
        "show_page_numbers": True,
        "page_num_position": "footer",
        "page_num_align": "right",
        "page_num_format": "roman_upper",
        "page_num_start": 2,
        "header_from_top_in": 0.45,
        "footer_from_bottom_in": 0.4,
        "header_border": True,
        "footer_border": True,
        "font_size_pt": 9,
        "bold": True,
        "italic": False,
    }

    r_create = client.post(
        "/api/documents",
        json={
            "title": "Annual Report",
            "content_html": "<h1>Executive Summary</h1><p>Body paragraph.</p>",
            "header_footer": hf_payload,
        },
    )
    assert r_create.status_code == 201
    doc = r_create.json()["document"]
    hf = doc["header_footer"]
    assert hf["different_first_page"] is True
    assert hf["different_odd_even"] is True
    assert hf["first_header_left"] == "Cover Header"
    assert hf["even_header_left"] == "Even Running Head"
    assert hf["page_num_format"] == "roman_upper"
    assert hf["page_num_start"] == 2
    assert hf["header_from_top_in"] == 0.45
    assert hf["header_border"] is True

    # Export to .docx and inspect OOXML section properties, headers, footers, & PAGE/NUMPAGES fields
    r_docx = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    assert r_docx.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_docx.content))
    sec = parsed.sections[0]
    assert sec.different_first_page_header_footer is True
    assert parsed.settings.odd_and_even_pages_header_footer is True
    assert abs(sec.header_distance.inches - 0.45) < 0.02
    assert abs(sec.footer_distance.inches - 0.40) < 0.02
    assert "Annual Report" in sec.header.paragraphs[0].text
    assert "Draft Review" in sec.header.paragraphs[0].text
    assert "Cover Header" in sec.first_page_header.paragraphs[0].text
    assert "First Page Footer" in sec.first_page_footer.paragraphs[0].text
    assert "Even Running Head" in sec.even_page_header.paragraphs[0].text
    assert "Even Footer" in sec.even_page_footer.paragraphs[0].text
    footer_xml = sec.footer.paragraphs[0]._p.xml
    assert "PAGE" in footer_xml
    assert "NUMPAGES" in footer_xml

    # Re-import that .docx and confirm header/footer options survive round-trip
    r_imp = client.post(
        "/api/documents/import",
        files={
            "file": (
                "hf_roundtrip.docx",
                r_docx.content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert r_imp.status_code == 201
    imp_hf = r_imp.json()["document"]["header_footer"]
    assert imp_hf["different_first_page"] is True
    assert imp_hf["different_odd_even"] is True
    assert "Cover Header" in imp_hf["first_header_left"]
    assert "Even Running Head" in imp_hf["even_header_left"]

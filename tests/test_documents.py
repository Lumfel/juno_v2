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


def test_word_rich_header_footer_styleref_logo_sanitization_and_docx(tmp_path: Path):
    """Phase 1: Rich multi-line HTML HF slots, strict XSS/CSS sanitization, logo embed + cleanup, & OOXML STYLEREF."""
    from PIL import Image

    media_dir = tmp_path / "media"
    app = create_app(
        mode="web",
        db_path=tmp_path / "hf_rich.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=media_dir,
    )
    client = TestClient(app)

    # 1. Upload a local PNG logo into media/
    buf = io.BytesIO()
    Image.new("RGB", (120, 60), color=(37, 99, 235)).save(buf, format="PNG")
    r_logo = client.post("/api/documents/media", files={"file": ("brand_logo.png", buf.getvalue(), "image/png")})
    assert r_logo.status_code == 201
    logo_url = r_logo.json()["media"]["url"]
    logo_fname = r_logo.json()["media"]["filename"]
    assert (media_dir / logo_fname).is_file()

    # 2. Save rich multi-line HTML with XSS injection attempts + dynamic STYLEREF/metadata fields + logo + tint
    r_doc = client.post(
        "/api/documents",
        json={
            "title": "Thesis Monograph",
            "content_html": "<h1>Chapter One</h1><p>Word count test sentence here.</p>",
            "header_footer": {
                "header_left": '<b><span style="color: #1f4e79; font-size: 13pt">{chapter}</span></b><br /><i onclick="alert(1)">{heading}</i><script>alert(1)</script>',
                "header_right": '<span style="color: #64748b; background: url(https://evil.example/x.png)">{author} · {date}</span>',
                "footer_left": "Words: {wordcount}",
                "footer_right": "Page {page} of {pages}",
                "author": "Dr. Clara Reyes",
                "header_border": True,
                "header_bg_tint": "#e2e8f0",
                "header_logo_url": logo_url,
                "header_logo_height_px": 40,
                "header_logo_align": "left",
                "footer_logo_url": "https://evil.example/tracker.png",  # must be rejected!
                "font_family": "Georgia; background: url(x)",  # CSS injection stripped!
            },
        },
    )
    assert r_doc.status_code == 201
    doc = r_doc.json()["document"]
    hf = doc["header_footer"]

    # Sanitization checks
    assert "<script" not in hf["header_left"].lower()
    assert "onclick" not in hf["header_left"].lower()
    assert "<b>" in hf["header_left"]
    assert "#1f4e79" in hf["header_left"].lower()
    assert "url(" not in hf["header_right"].lower()
    assert hf["header_logo_url"] == logo_url
    assert hf["footer_logo_url"] == ""
    assert ";" not in hf["font_family"]
    assert "url(" not in hf["font_family"].lower()

    # 3. Export .docx and verify rich runs, embedded logo drawing, shading tint, and STYLEREF / NUMWORDS fields
    r_docx = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    assert r_docx.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_docx.content))
    sec = parsed.sections[0]
    hdr_xml = sec.header.paragraphs[0]._p.xml
    ftr_xml = sec.footer.paragraphs[0]._p.xml

    assert 'STYLEREF "Heading 1"' in hdr_xml
    assert 'STYLEREF "Heading 2"' in hdr_xml
    assert "Dr. Clara Reyes" in sec.header.paragraphs[0].text
    assert "1F4E79" in hdr_xml.upper()  # rich run color preserved
    assert "E2E8F0" in hdr_xml.upper()  # Executive Band tint shading preserved
    assert "<w:drawing>" in hdr_xml or "blip" in hdr_xml  # embedded logo picture in header!
    assert "NUMWORDS" in ftr_xml
    assert "PAGE" in ftr_xml
    assert "NUMPAGES" in ftr_xml

    # 4. Clearing the header logo cleans up the unreferenced media file
    r_clear = client.patch(
        f"/api/documents/{doc['id']}",
        json={"header_footer": {**hf, "header_logo_url": ""}},
    )
    assert r_clear.status_code == 200
    assert not (media_dir / logo_fname).exists()


def test_word_section_breaks_link_to_previous_roman_arabic_and_mixed_orientation_docx(tmp_path: Path):
    """Phase 3: Next Page & Continuous section breaks, Link to Previous, Roman->Arabic numbering, & mixed Portrait/Landscape."""
    from docx.enum.section import WD_SECTION

    app = create_app(
        mode="web",
        db_path=tmp_path / "word_sections_p3.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    html = (
        "<h1>Preface</h1>"
        "<p>Front matter in Portrait with lowercase Roman numerals.</p>"
        '<div class="doc-section-break" data-section-id="sec_2" data-break-type="next_page" contenteditable="false">'
        "─── Section Break (Next Page) ───"
        "</div>"
        "<h1>Chapter Two</h1>"
        "<p>Wide table section in Landscape, 2 columns, restarting at page 1.</p>"
        '<div class="doc-section-break" data-section-id="sec_3" data-break-type="continuous" contenteditable="false">'
        "─── Section Break (Continuous) ───"
        "</div>"
        "<p>Closing continuous section linked to previous header.</p>"
    )

    sections_payload = [
        {
            "id": "sec_1",
            "break_type": "next_page",
            "orientation": "portrait",
            "columns": 1,
            "page_num_format": "roman_lower",
            "page_num_start": 1,
            "link_header_prev": False,
            "link_footer_prev": False,
            "header_footer": {
                "header_left": "Front Matter",
                "footer_right": "{page}",
                "show_page_numbers": True,
                "page_num_format": "roman_lower",
                "page_num_start": 1,
            },
        },
        {
            "id": "sec_2",
            "break_type": "next_page",
            "orientation": "landscape",
            "columns": 2,
            "page_num_format": "plain",
            "page_num_start": 1,
            "link_header_prev": False,
            "link_footer_prev": True,
            "header_footer": {
                "header_left": "Chapter Two Landscape",
                "footer_right": "{page}",
                "show_page_numbers": True,
                "page_num_format": "plain",
                "page_num_start": 1,
            },
        },
        {
            "id": "sec_3",
            "break_type": "continuous",
            "orientation": "portrait",
            "columns": 1,
            "page_num_format": "plain",
            "page_num_start": None,
            "link_header_prev": True,
            "link_footer_prev": True,
        },
    ]

    r_create = client.post(
        "/api/documents",
        json={
            "title": "Multi-Section Thesis",
            "page_size": "letter",
            "orientation": "portrait",
            "content_html": html,
            "header_footer": sections_payload[0]["header_footer"],
            "sections": sections_payload,
        },
    )
    assert r_create.status_code == 201
    doc = r_create.json()["document"]
    assert len(doc["sections"]) == 3
    assert doc["sections"][0]["page_num_format"] == "roman_lower"
    assert doc["sections"][1]["orientation"] == "landscape"
    assert doc["sections"][1]["columns"] == 2
    assert doc["sections"][1]["link_header_prev"] is False
    assert doc["sections"][1]["link_footer_prev"] is True
    assert doc["sections"][2]["break_type"] == "continuous"
    assert doc["sections"][2]["link_header_prev"] is True
    assert 'data-section-id="sec_2"' in doc["content_html"]
    assert 'data-break-type="continuous"' in doc["content_html"]

    # Standalone HTML export must hide/strip editor section-break markers
    r_html = client.get(f"/api/documents/{doc['id']}/export?format=html")
    assert r_html.status_code == 200
    assert "Section Break (Next Page)" not in r_html.text
    assert "doc-section-break" not in r_html.text

    # Export .docx and verify real OOXML <w:sectPr> breaks, mixed orientation, columns, Roman->Arabic, & Link to Previous
    r_docx = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    assert r_docx.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_docx.content))

    all_para_text = "\n".join(p.text for p in parsed.paragraphs)
    assert "Section Break (Next Page)" not in all_para_text
    assert "Section Break (Continuous)" not in all_para_text
    assert "Front matter in Portrait" in all_para_text
    assert "Wide table section in Landscape" in all_para_text

    assert len(parsed.sections) == 3
    s0, s1, s2 = parsed.sections

    # Section 1: Portrait, lowerRoman, independent header "Front Matter"
    assert s0.page_width < s0.page_height
    assert 'w:fmt="lowerRoman"' in s0._sectPr.xml
    assert "Front Matter" in s0.header.paragraphs[0].text

    # Section 2: Next Page, Landscape, 2 columns, restart at 1 decimal, unlinked header, linked footer
    assert s1.start_type == WD_SECTION.NEW_PAGE
    assert s1.page_width > s1.page_height
    assert 'w:num="2"' in s1._sectPr.xml
    assert 'w:start="1"' in s1._sectPr.xml
    assert 'w:fmt="decimal"' in s1._sectPr.xml
    assert s1.header.is_linked_to_previous is False
    assert "Chapter Two Landscape" in s1.header.paragraphs[0].text
    assert s1.footer.is_linked_to_previous is True

    # Section 3: Continuous break, back to Portrait, linked header & footer
    assert s2.start_type == WD_SECTION.CONTINUOUS
    assert s2.page_width < s2.page_height
    assert s2.header.is_linked_to_previous is True
    assert s2.footer.is_linked_to_previous is True


def test_word_phase4_ruler_tabs_style_sets_image_wrap_crop_and_captions_docx(tmp_path: Path):
    """Phase 4: Interactive ruler indents + tab stops, Live Style Sets, image wrap/crop, & Figure/Table captions + LOF."""
    from PIL import Image

    media_dir = tmp_path / "media"
    app = create_app(
        mode="web",
        db_path=tmp_path / "word_p4.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=media_dir,
    )
    client = TestClient(app)

    # 1. Upload 200x100 PNG image to verify non-destructive crop in .docx
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), color=(16, 185, 129)).save(buf, format="PNG")
    r_m = client.post("/api/documents/media", files={"file": ("diagram.png", buf.getvalue(), "image/png")})
    assert r_m.status_code == 201
    media_url = r_m.json()["media"]["url"]
    media_fname = r_m.json()["media"]["filename"]

    rich_html = (
        '<div class="juno-toc juno-lof" data-juno-lof="true">'
        '<div class="juno-toc-head"><strong>List of Figures &amp; Tables</strong></div>'
        '<p class="juno-lof-item"><a class="juno-lof-link" href="#cap-cap_f_1">Figure 1: Cropped chart</a></p>'
        "</div>"
        "<h1>Styled Heading One</h1>"
        "<h3>Styled Heading Three</h3>"
        '<p data-p-left="0.25" data-p-first="0" data-p-hang="0.5" data-p-right="0.2" '
        'data-p-tabs="1.5:left,3.25:center,5.5:right">'
        'ColA<span class="doc-tab" data-tab-align="left" style="min-width:48px">\u2003</span>ColB</p>'
        f'<figure data-wrap="square_right" data-align="right">'
        f'<img src="{media_url}" alt="Chart" data-w="45" data-crop="10,20,10,20" '
        'style="width:100%; clip-path: inset(10% 20% 10% 20%);" />'
        '<figcaption data-caption-kind="figure" data-caption-id="cap_f_1" data-caption-num="1">'
        "<strong>Figure 1:</strong> Cropped chart</figcaption></figure>"
        '<p style="clip-path: url(https://evil.example/a.svg)">Evil clip-path stripped</p>'
    )

    r_create = client.post(
        "/api/documents",
        json={
            "title": "Phase 4 Master Doc",
            "content_html": rich_html,
            "indents": {
                "first_line_in": 0.0,
                "hanging_in": 0.0,
                "left_in": 0.0,
                "right_in": 0.0,
                "tab_stops": [
                    {"pos_in": 1.5, "align": "left"},
                    {"pos_in": 3.25, "align": "center"},
                ],
            },
            "styles": {
                "h1": {
                    "font_family": "Georgia; background: url(x)",  # injection stripped
                    "font_size_pt": 26,
                    "color": "#1e3a8a",
                    "bold": True,
                },
                "h3": {
                    "font_family": "Calibri",
                    "font_size_pt": 13.5,
                    "color": "#0f766e",
                    "italic": True,
                },
            },
        },
    )
    assert r_create.status_code == 201
    doc = r_create.json()["document"]

    # Verify Style Set persistence & sanitization
    assert doc["styles"]["h1"]["font_size_pt"] == 26.0
    assert doc["styles"]["h1"]["color"] == "#1e3a8a"
    assert ";" not in doc["styles"]["h1"]["font_family"]
    assert "url(" not in doc["styles"]["h1"]["font_family"].lower()
    assert doc["styles"]["h3"]["italic"] is True

    # Verify tab_stops persistence
    assert len(doc["indents"]["tab_stops"]) == 2
    assert doc["indents"]["tab_stops"][1]["align"] == "center"

    # Verify HTML sanitizer kept valid inset() crop, wrap, captions, LOF, & stripped malicious clip-path: url(...)
    assert 'data-wrap="square_right"' in doc["content_html"]
    assert 'data-crop="10,20,10,20"' in doc["content_html"]
    assert "inset(10% 20% 10% 20%)" in doc["content_html"]
    assert 'data-juno-lof="true"' in doc["content_html"]
    assert 'data-p-tabs="1.5:left,3.25:center,5.5:right"' in doc["content_html"]
    assert "evil.example" not in doc["content_html"]

    # Export .docx and verify OOXML tabs, hanging indent, Style Sets, & non-destructive cropped image
    r_docx = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    assert r_docx.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_docx.content))

    # Original file on disk must remain 200x100 (non-destructive crop!)
    with Image.open(media_dir / media_fname) as orig_im:
        assert orig_im.size == (200, 100)

    # Embedded cropped image in .docx (exported as wp:anchor for square_right wrap) should be 120x80
    import zipfile as _zf
    with _zf.ZipFile(io.BytesIO(r_docx.content), "r") as zf:
        doc_xml_p4 = zf.read("word/document.xml").decode("utf-8")
        assert "wp:anchor" in doc_xml_p4
        assert "wp:wrapSquare" in doc_xml_p4
        media_entries = [n for n in zf.namelist() if n.startswith("word/media/")]
        assert len(media_entries) == 1
        with Image.open(io.BytesIO(zf.read(media_entries[0]))) as emb_im:
            assert emb_im.size == (120, 80)

    # Style Set propagated to H1 and H3 runs
    h1_p = next(p for p in parsed.paragraphs if "Styled Heading One" in p.text)
    assert h1_p.runs[0].font.size is not None and round(h1_p.runs[0].font.size.pt) == 26
    assert str(h1_p.runs[0].font.color.rgb).upper() == "1E3A8A"
    h3_p = next(p for p in parsed.paragraphs if "Styled Heading Three" in p.text)
    assert h3_p.runs[0].italic is True
    assert str(h3_p.runs[0].font.color.rgb).upper() == "0F766E"

    # Per-paragraph hanging indent + OOXML <w:tabs> exported
    tab_p = next(p for p in parsed.paragraphs if "ColA" in p.text and "ColB" in p.text)
    assert "\t" in tab_p.text
    assert tab_p.paragraph_format.first_line_indent is not None
    assert abs(tab_p.paragraph_format.first_line_indent.inches - (-0.5)) < 0.05
    assert 'w:val="center"' in tab_p._p.xml
    assert 'w:val="right"' in tab_p._p.xml

    # Caption survived into .docx
    assert any("Figure 1:" in p.text and "Cropped chart" in p.text for p in parsed.paragraphs)


def test_word_phase6_track_changes_sanitization_and_docx_export_modes(tmp_path: Path):
    """Phase 6: <ins class="doc-ins"> / <del class="doc-del"> sanitization & accept/reject/markup .docx export."""
    app = create_app(
        mode="web",
        db_path=tmp_path / "word_p6_tc.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    html_tc = (
        '<p>We should '
        '<del class="doc-del" data-author="Bob" data-ts="2026-12-24T10:00:00Z" onclick="alert(1)">delay</del>'
        '<ins class="doc-ins" data-author="Alice" data-ts="2026-12-24T10:01:00Z">accelerate</ins>'
        ' the launch.</p>'
    )
    r_create = client.post(
        "/api/documents",
        json={"title": "Redline Contract", "content_html": html_tc},
    )
    assert r_create.status_code == 201
    doc = r_create.json()["document"]

    # Strict sanitizer preserves <ins>/<del> + data-author/data-ts while stripping onclick
    assert '<ins class="doc-ins"' in doc["content_html"]
    assert '<del class="doc-del"' in doc["content_html"]
    assert 'data-author="Alice"' in doc["content_html"]
    assert 'data-author="Bob"' in doc["content_html"]
    assert "onclick" not in doc["content_html"].lower()

    # 1. track_mode=accept -> clean final document ("accelerate", no "delay")
    r_acc = client.get(f"/api/documents/{doc['id']}/export?format=docx&track_mode=accept")
    assert r_acc.status_code == 200
    p_acc = DocxDocument(io.BytesIO(r_acc.content))
    txt_acc = "\n".join(p.text for p in p_acc.paragraphs)
    assert "accelerate" in txt_acc
    assert "delay" not in txt_acc

    # 2. track_mode=reject -> original document ("delay", no "accelerate")
    r_rej = client.get(f"/api/documents/{doc['id']}/export?format=docx&track_mode=reject")
    assert r_rej.status_code == 200
    p_rej = DocxDocument(io.BytesIO(r_rej.content))
    txt_rej = "\n".join(p.text for p in p_rej.paragraphs)
    assert "delay" in txt_rej
    assert "accelerate" not in txt_rej

    # 3. track_mode=markup -> native OOXML <w:ins>/<w:del> with author/date + redline run styling
    r_mk = client.get(f"/api/documents/{doc['id']}/export?format=docx&track_mode=markup")
    assert r_mk.status_code == 200
    import zipfile as _zf
    with _zf.ZipFile(io.BytesIO(r_mk.content)) as zf_mk:
        mk_xml = zf_mk.read("word/document.xml").decode("utf-8")
    assert "<w:ins " in mk_xml
    assert 'w:author="Alice"' in mk_xml
    assert "accelerate" in mk_xml
    assert "059669" in mk_xml.upper()
    assert "<w:del " in mk_xml
    assert 'w:author="Bob"' in mk_xml
    assert "<w:delText" in mk_xml
    assert "delay" in mk_xml
    assert "DC2626" in mk_xml.upper()


def test_word_phase7_pagination_mirror_gutter_table_repeat_and_mail_merge(tmp_path: Path):
    """Phase 7: Keep w/ Next, Keep Lines, Widow/Orphan, Mirror+Gutter margins, Table Repeat Header+Formula, & CSV Mail Merge."""
    import zipfile

    app = create_app(
        mode="web",
        db_path=tmp_path / "word_p7.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    tpl_html = (
        '<h1 data-keep-next="true">Invitation for {{name}}</h1>'
        '<p data-keep-lines="true" data-widow-ctrl="true">Balance due: {{amount}}.</p>'
        '<table data-repeat-header="true">'
        "<thead><tr><th>Item</th><th>Qty</th></tr></thead>"
        "<tbody>"
        "<tr><td>Widget</td><td>10</td></tr>"
        '<tr><td>Total</td><td data-formula="=SUM(ABOVE)">10</td></tr>'
        '<tr><td>Bad</td><td data-formula="=EXEC(1)">0</td></tr>'
        "</tbody></table>"
    )

    r_create = client.post(
        "/api/documents",
        json={
            "title": "Bound Letter",
            "content_html": tpl_html,
            "margins": "custom",
            "custom_margins": {
                "top_in": 1.0,
                "bottom_in": 1.0,
                "left_in": 1.0,
                "right_in": 0.75,
                "mirror_margins": True,
                "gutter_in": 0.5,
            },
        },
    )
    assert r_create.status_code == 201
    doc = r_create.json()["document"]

    # Verify custom_margins persistence + strict attribute sanitization
    assert doc["custom_margins"]["mirror_margins"] is True
    assert abs(doc["custom_margins"]["gutter_in"] - 0.5) < 0.01
    assert 'data-keep-next="true"' in doc["content_html"]
    assert 'data-keep-lines="true"' in doc["content_html"]
    assert 'data-widow-ctrl="true"' in doc["content_html"]
    assert 'data-repeat-header="true"' in doc["content_html"]
    assert 'data-formula="=SUM(ABOVE)"' in doc["content_html"]
    assert "EXEC(" not in doc["content_html"]

    # Export .docx and inspect pagination controls, mirrorMargins, gutter, and tblHeader
    r_docx = client.get(f"/api/documents/{doc['id']}/export?format=docx")
    assert r_docx.status_code == 200
    parsed = DocxDocument(io.BytesIO(r_docx.content))
    assert "mirrorMargins" in parsed.settings.element.xml
    assert parsed.sections[0].gutter is not None
    assert abs(parsed.sections[0].gutter.inches - 0.5) < 0.05

    h1_p = next(p for p in parsed.paragraphs if "Invitation for" in p.text)
    assert h1_p.paragraph_format.keep_with_next is True
    body_p = next(p for p in parsed.paragraphs if "Balance due" in p.text)
    assert body_p.paragraph_format.keep_together is True
    assert body_p.paragraph_format.widow_control is True
    assert len(parsed.tables) == 1
    assert "tblHeader" in parsed.tables[0].rows[0]._tr.xml

    # Offline CSV Mail Merge -> individual .docx zip (with XSS payload sanitized!)
    rows = [
        {"name": "Alice Reyes", "amount": "$250"},
        {"name": "<script>alert(1)</script>Bob", "amount": "$400"},
    ]
    r_zip = client.post(
        f"/api/documents/{doc['id']}/mail-merge",
        json={"rows": rows, "output_format": "docx_zip", "filename_column": "name"},
    )
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = zf.namelist()
        assert len(names) == 2
        d1 = DocxDocument(io.BytesIO(zf.read(names[0])))
        t1 = "\n".join(p.text for p in d1.paragraphs)
        assert "Alice Reyes" in t1 and "$250" in t1
        d2 = DocxDocument(io.BytesIO(zf.read(names[1])))
        t2 = "\n".join(p.text for p in d2.paragraphs)
        assert "Bob" in t2 and "$400" in t2

    # Offline CSV Mail Merge -> combined printable HTML pack (escaped XSS + page break)
    r_pack = client.post(
        f"/api/documents/{doc['id']}/mail-merge",
        json={"rows": rows, "output_format": "html_pack"},
    )
    assert r_pack.status_code == 200
    assert "Alice Reyes" in r_pack.text
    assert "break-before: page" in r_pack.text
    assert "<script>" not in r_pack.text.lower()


def test_word_phase9_storyboard_mention_span_sanitization(tmp_path: Path):
    """Phase 9: Safe Storyboard @mention span attributes survive sanitization while malicious payloads are stripped."""
    app = create_app(
        mode="web",
        db_path=tmp_path / "word_p9.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    html_mentions = (
        '<p>Earlier, '
        '<span class="word-sb-mention" data-sb-node-id="sc_hero_1" title="Character: Aria">@Aria</span> '
        'met '
        '<span class="word-sb-mention" data-sb-node-id="bad&quot; onclick=alert(1)" title="Bad">@Evil</span>.'
        '</p>'
    )
    r = client.post(
        "/api/documents",
        json={"title": "Phase 9 Cross-Ref", "content_html": html_mentions},
    )
    assert r.status_code == 201
    saved_html = r.json()["document"]["content_html"]
    assert 'data-sb-node-id="sc_hero_1"' in saved_html
    assert 'title="Character: Aria"' in saved_html
    assert "onclick" not in saved_html.lower()
    assert "alert(1)" not in saved_html.lower()


def test_word_phase6_wp_anchor_hf_logos_and_widgets_docx_export(tmp_path: Path):
    """Phase 6: Floating wp:anchor wrap modes, rotation, alt text, H/F washout+behind logos, and widgets export well-formed OOXML."""
    import xml.etree.ElementTree as ET
    import zipfile
    from PIL import Image

    media_dir = tmp_path / "media"
    app = create_app(
        mode="web",
        db_path=tmp_path / "word_p6.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=media_dir,
    )
    client = TestClient(app)

    buf = io.BytesIO()
    Image.new("RGB", (160, 80), color=(46, 117, 182)).save(buf, format="PNG")
    r_m = client.post("/api/documents/media", files={"file": ("logo_fig.png", buf.getvalue(), "image/png")})
    assert r_m.status_code == 201
    media_url = r_m.json()["media"]["url"]

    rich_html = (
        f'<figure data-wrap="square_left" data-align="left"><img src="{media_url}" data-w-px="240" data-h-px="120" data-rot="30" alt="Floating Diagram" /></figure>'
        f'<figure data-wrap="tight"><img src="{media_url}" alt="Tight Wrap" /></figure>'
        f'<figure data-wrap="through"><img src="{media_url}" alt="Through Wrap" /></figure>'
        f'<figure data-wrap="top_bottom"><img src="{media_url}" alt="Top Bottom Wrap" /></figure>'
        f'<figure data-wrap="behind" data-x="40" data-y="18"><img src="{media_url}" alt="Behind Watermark" /></figure>'
        f'<figure data-wrap="in_front" data-x="20" data-y="10"><img src="{media_url}" alt="In Front Overlay" /></figure>'
        '<div class="doc-equation"><span class="eq-formula">a² + b² = c²</span></div>'
        '<div class="doc-smartart sa-process" data-smartart="process"><div class="sa-node"><p><strong>Discover</strong></p></div></div>'
        '<div class="juno-lof" data-juno-lof="true"><p><strong>List of Figures</strong></p><p>Figure 1: Floating Diagram</p></div>'
        '<div class="doc-index" data-juno-index="true"><div class="doc-idx-head"><strong>Index</strong></div><p>A — Architecture</p></div>'
        '<div class="doc-toa" data-juno-toa="true"><div class="doc-toa-head"><strong>Table of Authorities</strong></div><p>Cases — Roe v. Demo</p></div>'
    )
    r_c = client.post(
        "/api/documents",
        json={
            "title": "Phase 6 Export Parity",
            "content_html": rich_html,
            "header_footer": {
                "header_left": "Juno Corp",
                "header_logo_url": media_url,
                "header_logo_align": "left",
                "header_logo_height_px": 36,
                "header_logo_opacity": 0.6,
                "header_logo_washout": True,
                "header_logo_behind": True,
                "footer_right": "Confidential",
                "footer_logo_url": media_url,
                "footer_logo_align": "right",
                "footer_logo_height_px": 24,
            },
        },
    )
    assert r_c.status_code == 201
    doc_id = r_c.json()["document"]["id"]

    r_exp = client.get(f"/api/documents/{doc_id}/export?format=docx")
    assert r_exp.status_code == 200
    assert r_exp.content[:2] == b"PK"

    with zipfile.ZipFile(io.BytesIO(r_exp.content), "r") as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        hdr_xml = zf.read("word/header1.xml").decode("utf-8")
        ftr_xml = zf.read("word/footer1.xml").decode("utf-8")

        # All 3 OOXML parts must parse cleanly as well-formed XML
        ET.fromstring(doc_xml)
        ET.fromstring(hdr_xml)
        ET.fromstring(ftr_xml)

        # Verify wp:anchor wrap modes, behindDoc, rotation (30*60000 = 1800000), and alt text descr
        assert "wp:anchor" in doc_xml
        assert "wp:wrapSquare" in doc_xml
        assert "wp:wrapTight" in doc_xml
        assert "wp:wrapThrough" in doc_xml
        assert "wp:wrapTopAndBottom" in doc_xml
        assert "wp:wrapNone" in doc_xml
        assert 'behindDoc="1"' in doc_xml
        assert 'rot="1800000"' in doc_xml
        assert 'descr="Floating Diagram"' in doc_xml

        # Verify Header & Footer drawings (<w:hdr> behind-text anchor + <w:ftr> drawing)
        assert "w:drawing" in hdr_xml
        assert "wp:anchor" in hdr_xml
        assert 'behindDoc="1"' in hdr_xml
        assert "w:drawing" in ftr_xml

    parsed = DocxDocument(io.BytesIO(r_exp.content))
    full_text = "\n".join(p.text for p in parsed.paragraphs)
    assert "a² + b² = c²" in full_text
    assert "Discover" in full_text
    assert "List of Figures" in full_text
    assert "Index" in full_text
    assert "Table of Authorities" in full_text



"""Unit & FastAPI integration tests for Phase 7 Juno Slides (`decks` + offline `.pptx` export)."""

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from pptx import Presentation

from backend.api import create_app
from backend.core import VALID_SLIDE_LAYOUTS, DecksService, JunoDatabase


def _create_sample_gallery_png(gallery_dir: Path, filename: str = "swiss_poster.png") -> Path:
    gallery_dir.mkdir(parents=True, exist_ok=True)
    path = gallery_dir / filename
    img = Image.new("RGB", (640, 360), color=(24, 96, 168))
    img.save(path, format="PNG")
    return path


def test_decks_crud_all_six_layouts_gallery_embed_and_pptx_export(tmp_path: Path):
    db = JunoDatabase(tmp_path / "slides.db")
    gal_dir = tmp_path / "gallery"
    _create_sample_gallery_png(gal_dir, "swiss_poster.png")
    svc = DecksService(db, gallery_dir=gal_dir)

    slides = [
        {"layout": "title", "heading": "Juno Slides Keynote", "subheading": "Offline Suite", "notes": "Intro note"},
        {"layout": "title_body", "heading": "Overview", "body": "Point A\nPoint B", "notes": "Body note"},
        {"layout": "two_column", "heading": "Compare", "body": "Left 1", "body_right": "Right 1", "notes": ""},
        {"layout": "image_right", "heading": "Artwork", "body": "Swiss Print", "image_filename": "swiss_poster.png", "notes": "Show art"},
        {"layout": "image_full", "heading": "Full Bleed", "image_filename": "swiss_poster.png", "notes": ""},
        {"layout": "quote", "heading": "Quiet tools empower deep work.", "subheading": "Juno", "notes": "Pause here"},
    ]
    assert len(slides) == len(VALID_SLIDE_LAYOUTS)

    created = svc.create_deck(title="Design Review", dialect="en-GB", theme_preset="swiss_white", slides=slides)
    assert created["id"] > 0
    assert created["slide_count"] == 6
    assert created["theme_preset"] == "swiss_white"

    # Export to real .pptx binary and verify via python-pptx
    pptx_bytes, filename = svc.export_pptx_bytes(created["id"])
    assert filename == "Design Review.pptx"
    assert pptx_bytes[:2] == b"PK"

    prs = Presentation(io.BytesIO(pptx_bytes))
    assert len(prs.slides) == 6
    # Verify speaker notes on Slide 1 and Slide 6
    assert "Intro note" in prs.slides[0].notes_slide.notes_text_frame.text
    assert "Pause here" in prs.slides[5].notes_slide.notes_text_frame.text
    # Verify Picture shapes embedded on image_right (slide 4) and image_full (slide 5)
    assert any(shape.shape_type == 13 for shape in prs.slides[3].shapes)  # MSO_SHAPE_TYPE.PICTURE == 13
    assert any(shape.shape_type == 13 for shape in prs.slides[4].shapes)

    # Path traversal filenames must be stripped cleanly
    updated = svc.update_deck(
        created["id"],
        title="Renamed Review",
        slides=[{"layout": "image_right", "heading": "Safe", "image_filename": "../../secret.png"}],
    )
    assert updated is not None
    assert updated["title"] == "Renamed Review"
    assert updated["slides"][0]["image_filename"] == ""
    assert svc.delete_deck(created["id"]) is True
    assert svc.get_deck(created["id"]) is None


def test_decks_fastapi_endpoints(tmp_path: Path):
    gal_dir = tmp_path / "gallery"
    _create_sample_gallery_png(gal_dir, "poster.png")
    app = create_app(
        mode="web",
        db_path=tmp_path / "api_slides.db",
        music_dir=tmp_path / "music",
        gallery_dir=gal_dir,
    )
    client = TestClient(app)

    r_create = client.post(
        "/api/decks",
        json={"title": "Q4 Pitch", "dialect": "en-US", "theme_preset": "juno_night"},
    )
    assert r_create.status_code == 201
    deck_id = r_create.json()["deck"]["id"]
    assert r_create.json()["deck"]["slide_count"] == 2

    r_patch = client.patch(
        f"/api/decks/{deck_id}",
        json={
            "slides": [
                {"id": "s1", "layout": "title", "heading": "Q4 Pitch", "subheading": "Offline"},
                {"id": "s2", "layout": "image_full", "heading": "Poster", "image_filename": "poster.png"},
            ]
        },
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["deck"]["slides"][1]["image_filename"] == "poster.png"

    r_exp = client.get(f"/api/decks/{deck_id}/export")
    assert r_exp.status_code == 200
    assert "presentationml.presentation" in r_exp.headers["content-type"]
    assert r_exp.content[:2] == b"PK"

    r_del = client.delete(f"/api/decks/{deck_id}")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] is True


def test_slides_pro_freeform_objects_native_charts_and_pptx_import(tmp_path: Path):
    """Overhaul Phase C: 6 themes, freeform text/shape/image/table/chart, native .pptx export & import."""
    gal_dir = tmp_path / "gallery"
    media_dir = tmp_path / "media"
    _create_sample_gallery_png(gal_dir, "hero_art.png")

    app = create_app(
        mode="web",
        db_path=tmp_path / "slides_pro.db",
        music_dir=tmp_path / "music",
        gallery_dir=gal_dir,
        media_dir=media_dir,
    )
    client = TestClient(app)

    # 1. Verify all 7 curated themes (including Match Juno Theme) exposed via GET /api/decks/themes
    r_themes = client.get("/api/decks/themes")
    assert r_themes.status_code == 200
    themes = r_themes.json()["themes"]
    assert len(themes) >= 7
    assert "match_juno" in themes
    assert "emerald_exec" in themes
    assert "gradient_prism" in themes

    # 2. Create a deck with all 5 freeform object kinds on 2 slides
    pro_slides = [
        {
            "id": "pro_s1",
            "layout": "blank",
            "transition": "zoom",
            "transition_ms": 500,
            "background": {"color": "#06281E", "gradient": "", "image_filename": ""},
            "notes": "Open with our Q4 executive trajectory.",
            "elements": [
                {
                    "id": "e_title",
                    "kind": "text",
                    "x": 6,
                    "y": 6,
                    "w": 88,
                    "h": 14,
                    "z": 1,
                    "text": "Q4 Board Keynote",
                    "font_family": "Georgia",
                    "font_size": 36,
                    "bold": True,
                    "align": "left",
                },
                {
                    "id": "e_shape",
                    "kind": "shape",
                    "x": 6,
                    "y": 24,
                    "w": 26,
                    "h": 16,
                    "z": 2,
                    "shape_kind": "callout",
                    "fill": "#0B3B2D",
                    "stroke": "#F59E0B",
                    "stroke_width": 3,
                    "text": "100% Offline",
                },
                {
                    "id": "e_chart",
                    "kind": "chart",
                    "x": 6,
                    "y": 44,
                    "w": 46,
                    "h": 48,
                    "z": 3,
                    "chart_type": "bar",
                    "title": "Revenue ($K)",
                    "labels": ["Q1", "Q2", "Q3", "Q4"],
                    "values": [20, 35, 55, 88],
                    "color": "#F59E0B",
                },
                {
                    "id": "e_tbl",
                    "kind": "table",
                    "x": 55,
                    "y": 24,
                    "w": 39,
                    "h": 40,
                    "z": 4,
                    "rows": [["Metric", "Result"], ["Velocity", "+42%"], ["Uptime", "100%"]],
                    "header_row": True,
                    "accent_color": "#F59E0B",
                },
            ],
        },
        {
            "id": "pro_s2",
            "layout": "blank",
            "transition": "slide",
            "notes": "Gallery artwork slide.",
            "elements": [
                {
                    "id": "e_img",
                    "kind": "image",
                    "x": 15,
                    "y": 10,
                    "w": 70,
                    "h": 75,
                    "z": 1,
                    "src_kind": "gallery",
                    "filename": "hero_art.png",
                    "fit": "contain",
                    "radius": 12,
                }
            ],
        },
    ]

    r_create = client.post(
        "/api/decks",
        json={
            "title": "Executive Pro Deck",
            "dialect": "en-US",
            "theme_preset": "emerald_exec",
            "slides": pro_slides,
        },
    )
    assert r_create.status_code == 201
    deck = r_create.json()["deck"]
    deck_id = deck["id"]
    assert deck["theme_preset"] == "emerald_exec"
    assert len(deck["slides"][0]["elements"]) == 4

    # 3. Export native .pptx and inspect OOXML structures via python-pptx
    r_exp = client.get(f"/api/decks/{deck_id}/export")
    assert r_exp.status_code == 200
    assert r_exp.content[:2] == b"PK"

    prs = Presentation(io.BytesIO(r_exp.content))
    assert len(prs.slides) == 2
    s1_shapes = list(prs.slides[0].shapes)
    assert any(sh.has_table for sh in s1_shapes)
    assert any(sh.has_chart for sh in s1_shapes)
    assert "Q4 executive trajectory" in prs.slides[0].notes_slide.notes_text_frame.text
    # Slide 2 has embedded picture
    assert any(sh.shape_type == 13 for sh in prs.slides[1].shapes)

    # 4. Re-import the exported .pptx via POST /api/decks/import
    r_imp = client.post(
        "/api/decks/import",
        files={
            "file": (
                "roundtrip_deck.pptx",
                r_exp.content,
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
        },
        data={"dialect": "en-GB"},
    )
    assert r_imp.status_code == 201
    imp = r_imp.json()["deck"]
    assert imp["title"] == "roundtrip_deck"
    assert imp["dialect"] == "en-GB"
    assert imp["slide_count"] == 2
    s1_kinds = {el["kind"] for el in imp["slides"][0]["elements"]}
    assert "text" in s1_kinds
    assert "table" in s1_kinds
    assert "chart" in s1_kinds
    assert "Q4 executive trajectory" in imp["slides"][0]["notes"]

    # Verify embedded image on Slide 2 was extracted safely to media_dir on disk
    s2_imgs = [el for el in imp["slides"][1]["elements"] if el["kind"] == "image"]
    assert len(s2_imgs) == 1
    assert s2_imgs[0]["src_kind"] == "media"
    assert (media_dir / s2_imgs[0]["filename"]).is_file()

    # Reject corrupted .pptx cleanly
    r_bad = client.post(
        "/api/decks/import",
        files={"file": ("corrupt.pptx", b"not-a-pptx-archive", "application/octet-stream")},
    )
    assert r_bad.status_code == 400


def test_slides_pro_phase_d3_shapes_animations_hidden_and_footer_pptx(tmp_path: Path):
    """Phase D3: extra shapes, shadows, click-to-reveal animations, match_juno theme, hidden slides, footers & slide numbers."""
    app = create_app(
        mode="web",
        db_path=tmp_path / "slides_d3.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    slides = [
        {
            "id": "d3_s1",
            "layout": "blank",
            "hidden": False,
            "show_slide_number": True,
            "footer_text": "Juno Board Deck",
            "notes": "Visible slide with D3 shapes and animations.",
            "elements": [
                {
                    "id": "el_tri",
                    "kind": "shape",
                    "x": 6,
                    "y": 12,
                    "w": 18,
                    "h": 24,
                    "z": 1,
                    "shape_kind": "triangle",
                    "fill": "#0B72A8",
                    "stroke": "#FFFFFF",
                    "stroke_width": 2,
                    "shadow": True,
                    "anim": "fade_in",
                    "anim_order": 1,
                    "text": "Tri",
                },
                {
                    "id": "el_star",
                    "kind": "shape",
                    "x": 28,
                    "y": 12,
                    "w": 18,
                    "h": 24,
                    "z": 2,
                    "shape_kind": "star",
                    "fill": "#F59E0B",
                    "stroke": "#FFFFFF",
                    "stroke_width": 2,
                    "shadow": True,
                    "anim": "fly_up",
                    "anim_order": 2,
                    "text": "Star",
                },
                {
                    "id": "el_dia",
                    "kind": "shape",
                    "x": 50,
                    "y": 12,
                    "w": 18,
                    "h": 24,
                    "z": 3,
                    "shape_kind": "diamond",
                    "fill": "#10B981",
                    "stroke": "#FFFFFF",
                    "stroke_width": 2,
                    "shadow": True,
                    "anim": "zoom_in",
                    "anim_order": 3,
                    "text": "Dia",
                },
                {
                    "id": "el_badge",
                    "kind": "shape",
                    "x": 72,
                    "y": 12,
                    "w": 22,
                    "h": 14,
                    "z": 4,
                    "shape_kind": "badge",
                    "fill": "#6366F1",
                    "stroke": "#FFFFFF",
                    "stroke_width": 2,
                    "shadow": False,
                    "anim": "none",
                    "anim_order": 0,
                    "text": "NEW",
                    "line_height": 1.35,
                },
            ],
        },
        {
            "id": "d3_s2_hidden",
            "layout": "blank",
            "hidden": True,
            "show_slide_number": True,
            "footer_text": "Should Not Export",
            "notes": "Draft hidden slide",
            "elements": [
                {
                    "id": "el_hidden_txt",
                    "kind": "text",
                    "x": 10,
                    "y": 20,
                    "w": 80,
                    "h": 20,
                    "z": 1,
                    "text": "Secret Draft",
                    "line_height": 1.5,
                }
            ],
        },
    ]

    r_create = client.post(
        "/api/decks",
        json={
            "title": "Phase D3 Pro Deck",
            "dialect": "en-US",
            "theme_preset": "match_juno",
            "slides": slides,
        },
    )
    assert r_create.status_code == 201
    deck_id = r_create.json()["deck"]["id"]

    r_get = client.get(f"/api/decks/{deck_id}")
    assert r_get.status_code == 200
    deck = r_get.json()["deck"]
    assert deck["theme_preset"] == "match_juno"
    assert len(deck["slides"]) == 2
    s1 = deck["slides"][0]
    s2 = deck["slides"][1]
    assert s1["hidden"] is False
    assert s1["show_slide_number"] is True
    assert s1["footer_text"] == "Juno Board Deck"
    assert s2["hidden"] is True
    assert [e["shape_kind"] for e in s1["elements"]] == ["triangle", "star", "diamond", "badge"]
    assert [e["anim"] for e in s1["elements"]] == ["fade_in", "fly_up", "zoom_in", "none"]
    assert [e["anim_order"] for e in s1["elements"]] == [1, 2, 3, 0]
    assert s1["elements"][0]["shadow"] is True
    assert abs(s2["elements"][0]["line_height"] - 1.5) < 0.01

    # Export .pptx: hidden slide must be omitted, shapes + footer + slide number must render
    r_exp = client.get(f"/api/decks/{deck_id}/export")
    assert r_exp.status_code == 200
    prs = Presentation(io.BytesIO(r_exp.content))
    assert len(prs.slides) == 1

    all_text = "\n".join(
        sh.text_frame.text for sh in prs.slides[0].shapes if sh.has_text_frame
    )
    assert "Tri" in all_text
    assert "Star" in all_text
    assert "Dia" in all_text
    assert "NEW" in all_text
    assert "Juno Board Deck" in all_text
    assert "1 / 1" in all_text
    assert "Secret Draft" not in all_text


def test_slides_dynamic_header_footer_slide_master_and_pptx_parity(tmp_path: Path):
    """Phase 2: Dynamic 3-zone Slide Header/Footer, Live Slide Master, title suppression, per-slide override & PPTX export."""
    media_dir = tmp_path / "media"
    app = create_app(
        mode="web",
        db_path=tmp_path / "slides_p2_hf.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=media_dir,
    )
    client = TestClient(app)

    # 1. Upload a local corner logo into media/
    logo_buf = io.BytesIO()
    Image.new("RGB", (160, 80), color=(14, 165, 233)).save(logo_buf, format="PNG")
    r_logo = client.post("/api/documents/media", files={"file": ("master_logo.png", logo_buf.getvalue(), "image/png")})
    assert r_logo.status_code == 201
    logo_url = r_logo.json()["media"]["url"]

    slides = [
        {
            "id": "p2_s1",
            "layout": "title",
            "heading": "Opening Cover",
            "elements": [
                {"id": "t1", "kind": "text", "x": 10, "y": 35, "w": 80, "h": 18, "text": "Opening Cover", "font_size": 40, "bold": True}
            ],
        },
        {
            "id": "p2_s2",
            "layout": "title_body",
            "heading": "Growth Drivers",
            "section_name": "Market Strategy",
            "elements": [
                {"id": "t2", "kind": "text", "x": 8, "y": 14, "w": 84, "h": 14, "text": "Growth Drivers", "font_size": 30, "bold": True}
            ],
        },
        {
            "id": "p2_s3",
            "layout": "title_body",
            "heading": "Appendix Data",
            "hide_master_graphics": True,
            "header_footer_override": {
                "footer_left": "Custom Slide 3 Note",
                "show_date": False,
                "show_slide_number": True,
                "slide_num_format": "plain",
                "dont_show_on_title": False,
            },
            "elements": [
                {"id": "t3", "kind": "text", "x": 8, "y": 14, "w": 84, "h": 14, "text": "Appendix Data", "font_size": 30, "bold": True}
            ],
        },
    ]

    r_create = client.post(
        "/api/decks",
        json={
            "title": "Board Keynote",
            "dialect": "en-US",
            "theme_preset": "juno_night",
            "slides": slides,
            "deck_meta": {
                "headerFooter": {
                    "header_left": "{section}",
                    "header_center": "",
                    "header_right": "{title}",
                    "footer_left": "Confidential",
                    "footer_center": "",
                    "footer_right": "",
                    "show_date": True,
                    "date_mode": "fixed",
                    "fixed_date": "Q4 2026",
                    "date_zone": "footer_center",
                    "show_slide_number": True,
                    "slide_num_format": "slide_x_of_y",
                    "slide_num_start": 1,
                    "slide_num_zone": "footer_right",
                    "dont_show_on_title": True,
                    "font_family": "Segoe UI; background: url(x)",  # injection stripped
                    "font_size": 11,
                    "color": "#cbd5e1",
                    "opacity": 0.85,
                    "header_divider": True,
                    "footer_divider": True,
                },
                "slideMaster": {
                    "logo_url": logo_url,
                    "logo_position": "top_right",
                    "logo_height_px": 32,
                    "accent_bar_position": "top",
                    "accent_bar_color": "#38bdf8",
                    "accent_bar_thickness_px": 6,
                    "title_font_family": "Georgia",
                    "body_font_family": "Segoe UI",
                },
                "sections": [
                    {"id": "sec1", "title": "Market Strategy", "startSlideId": "p2_s2", "collapsed": False}
                ],
            },
        },
    )
    assert r_create.status_code == 201
    deck = r_create.json()["deck"]
    meta = deck["deck_meta"]
    assert meta["headerFooter"]["header_left"] == "{section}"
    assert meta["headerFooter"]["dont_show_on_title"] is True
    assert ";" not in meta["headerFooter"]["font_family"]
    assert meta["slideMaster"]["logo_url"] == logo_url
    assert meta["slideMaster"]["accent_bar_position"] == "top"

    # Reject external non-local logo URL cleanly via sanitization
    r_ext = client.patch(
        f"/api/decks/{deck['id']}",
        json={"deck_meta": {**meta, "slideMaster": {**meta["slideMaster"], "logo_url": "https://evil.example/logo.png"}}},
    )
    assert r_ext.status_code == 200
    assert r_ext.json()["deck"]["deck_meta"]["slideMaster"]["logo_url"] == ""

    # Restore valid local logo and export .pptx
    r_fix = client.patch(
        f"/api/decks/{deck['id']}",
        json={"deck_meta": meta},
    )
    assert r_fix.status_code == 200

    r_exp = client.get(f"/api/decks/{deck['id']}/export")
    assert r_exp.status_code == 200
    prs = Presentation(io.BytesIO(r_exp.content))
    assert len(prs.slides) == 3

    def _slide_text(slide_obj) -> str:
        return "\n".join(sh.text_frame.text for sh in slide_obj.shapes if sh.has_text_frame)

    def _has_picture(slide_obj) -> bool:
        return any(sh.shape_type == 13 for sh in slide_obj.shapes)

    # Slide 1 (title slide): Header/Footer/Date/Slide Number suppressed, Master Logo present
    s1_txt = _slide_text(prs.slides[0])
    assert "Opening Cover" in s1_txt
    assert "Confidential" not in s1_txt
    assert "Q4 2026" not in s1_txt
    assert "Slide 1 of 3" not in s1_txt
    assert _has_picture(prs.slides[0]) is True

    # Slide 2: Dynamic Header ({section} + {title}), Footer (Confidential + Q4 2026 + Slide 2 of 3), Master Logo present
    s2_txt = _slide_text(prs.slides[1])
    assert "Market Strategy" in s2_txt
    assert "Board Keynote" in s2_txt
    assert "Confidential" in s2_txt
    assert "Q4 2026" in s2_txt
    assert "Slide 2 of 3" in s2_txt
    assert _has_picture(prs.slides[1]) is True

    # Slide 3: Per-slide override applied, Master Logo hidden (`hide_master_graphics = True`)
    s3_txt = _slide_text(prs.slides[2])
    assert "Custom Slide 3 Note" in s3_txt
    assert "Q4 2026" not in s3_txt
    assert "3" in s3_txt
    assert _has_picture(prs.slides[2]) is False


def test_slides_phase5_smart_connectors_custom_shows_and_pptx_export(tmp_path: Path):
    """Phase 5: Smart Connectors (straight/elbow/curved snapped to ports), Custom Shows persistence, & .pptx connector export."""
    app = create_app(
        mode="web",
        db_path=tmp_path / "slides_p5.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    slides = [
        {
            "id": "p5_s1",
            "layout": "blank",
            "heading": "Architecture Flow",
            "notes": "Walk through the connected components.",
            "elements": [
                {
                    "id": "box_a",
                    "kind": "shape",
                    "shape_kind": "rounded",
                    "x": 10,
                    "y": 30,
                    "w": 22,
                    "h": 20,
                    "z": 1,
                    "text": "Input",
                },
                {
                    "id": "box_b",
                    "kind": "shape",
                    "shape_kind": "rounded",
                    "x": 62,
                    "y": 30,
                    "w": 22,
                    "h": 20,
                    "z": 2,
                    "text": "Output",
                },
                {
                    "id": "conn_1",
                    "kind": "connector",
                    "x": 32,
                    "y": 40,
                    "w": 30,
                    "h": 4,
                    "z": 3,
                    "connector_style": "elbow",
                    "start_el_id": "box_a",
                    "start_port": "right",
                    "end_el_id": "box_b",
                    "end_port": "left",
                    "x1": 32,
                    "y1": 40,
                    "x2": 62,
                    "y2": 40,
                    "stroke": "#38BDF8",
                    "stroke_width": 3,
                    "arrow_end": True,
                },
            ],
        },
        {
            "id": "p5_s2",
            "layout": "title_body",
            "heading": "Deep Dive",
            "body": "Metric A\nMetric B",
        },
        {
            "id": "p5_s3",
            "layout": "title_body",
            "heading": "Closing Ask",
            "body": "Approve Q4 roadmap",
        },
    ]

    r_create = client.post(
        "/api/decks",
        json={
            "title": "Phase 5 Pitch",
            "dialect": "en-US",
            "theme_preset": "juno_night",
            "slides": slides,
            "deck_meta": {
                "customShows": [
                    {"id": "sh_pitch", "name": "5-Min Pitch", "slideIds": ["p5_s1", "p5_s3"]},
                ]
            },
        },
    )
    assert r_create.status_code == 201
    deck = r_create.json()["deck"]

    # Smart Connector persisted with port attachments
    s1_conns = [e for e in deck["slides"][0]["elements"] if e["kind"] == "connector"]
    assert len(s1_conns) == 1
    assert s1_conns[0]["connector_style"] == "elbow"
    assert s1_conns[0]["start_el_id"] == "box_a"
    assert s1_conns[0]["start_port"] == "right"
    assert s1_conns[0]["end_el_id"] == "box_b"
    assert s1_conns[0]["end_port"] == "left"

    # Custom Shows persisted in SQLite deck_meta
    shows = deck["deck_meta"]["customShows"]
    assert len(shows) == 1
    assert shows[0]["name"] == "5-Min Pitch"
    assert shows[0]["slideIds"] == ["p5_s1", "p5_s3"]

    # Export .pptx and verify connector shape + arrowhead XML exported cleanly
    r_exp = client.get(f"/api/decks/{deck['id']}/export")
    assert r_exp.status_code == 200
    prs = Presentation(io.BytesIO(r_exp.content))
    assert len(prs.slides) == 3
    slide1_xml = prs.slides[0]._element.xml
    assert "cxnSp" in slide1_xml  # genuine PowerPoint connector element
    assert "tailEnd" in slide1_xml  # arrowhead present


def test_slides_phase8_crop_shape_filters_custom_svg_and_summary_zoom_pptx(tmp_path: Path):
    """Phase 8: Image crop_shape/color_filter/alt_text, merged custom_svg sanitization, summaryZoomSlideId & .pptx export."""
    from PIL import Image as PilImage

    media_dir = tmp_path / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(
        mode="web",
        db_path=tmp_path / "slides_p8.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=media_dir,
    )
    client = TestClient(app)

    # Create a small colorful PNG in media_dir and snapshot its original bytes
    png_buf = io.BytesIO()
    PilImage.new("RGB", (64, 64), (240, 110, 40)).save(png_buf, format="PNG")
    orig_png_bytes = png_buf.getvalue()
    (media_dir / "hero.png").write_bytes(orig_png_bytes)

    slides = [
        {
            "id": "p8_zoom",
            "layout": "blank",
            "heading": "Summary Zoom",
            "elements": [
                {
                    "id": "img_circle",
                    "kind": "image",
                    "x": 8,
                    "y": 14,
                    "w": 30,
                    "h": 42,
                    "src_kind": "media",
                    "filename": "hero.png",
                    "crop_shape": "circle",
                    "color_filter": "grayscale",
                    "alt_text": "Team milestone portrait",
                },
                {
                    "id": "merged_vec",
                    "kind": "shape",
                    "shape_kind": "custom_svg",
                    "merge_op": "subtract",
                    "x": 45,
                    "y": 18,
                    "w": 38,
                    "h": 36,
                    "fill": "#0EA5E9",
                    "stroke": "#FFFFFF",
                    "svg_paths": [
                        {"d": "M 0 0 L 200 0 L 200 120 L 0 120 Z", "fill": "#0EA5E9", "stroke": "#FFFFFF"},
                        {"d": "M 40 20 L 160 20 L 160 100 L 40 100 Z", "fill": "#F97316", "stroke": "#FFFFFF"},
                        {"d": "M 0 0 <script>alert(1)</script>", "fill": "url(evil)", "stroke": "#fff;color:red"},
                    ],
                },
            ],
        }
    ]

    r_create = client.post(
        "/api/decks",
        json={
            "title": "Phase 8 Showcase",
            "dialect": "en-US",
            "theme_preset": "juno_night",
            "slides": slides,
            "deck_meta": {
                "summaryZoomSlideId": "p8_zoom",
            },
        },
    )
    assert r_create.status_code == 201
    deck = r_create.json()["deck"]
    assert deck["deck_meta"]["summaryZoomSlideId"] == "p8_zoom"

    els = {e["id"]: e for e in deck["slides"][0]["elements"]}
    assert els["img_circle"]["crop_shape"] == "circle"
    assert els["img_circle"]["color_filter"] == "grayscale"
    assert els["img_circle"]["alt_text"] == "Team milestone portrait"

    # Malicious SVG path string must be stripped; only the 2 safe paths survive
    assert els["merged_vec"]["shape_kind"] == "custom_svg"
    assert els["merged_vec"]["merge_op"] == "subtract"
    assert len(els["merged_vec"]["svg_paths"]) == 2

    # Export .pptx: non-destructive filter/mask + alt-text descr exported, original disk PNG untouched
    r_exp = client.get(f"/api/decks/{deck['id']}/export")
    assert r_exp.status_code == 200
    assert (media_dir / "hero.png").read_bytes() == orig_png_bytes

    prs = Presentation(io.BytesIO(r_exp.content))
    assert len(prs.slides) == 1
    slide_xml = prs.slides[0]._element.xml
    assert 'descr="Team milestone portrait"' in slide_xml


def test_slides_phase6_equation_media_motion_path_and_wipe_roundtrip(tmp_path: Path):
    """Phase 6: Equation, local media, motion_path metadata, and wipe transition persist and export cleanly to .pptx."""
    import xml.etree.ElementTree as ET

    app = create_app(
        mode="web",
        db_path=tmp_path / "decks_p6.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
        media_dir=tmp_path / "media",
    )
    client = TestClient(app)

    slides = [
        {
            "id": "p6_s1",
            "layout": "blank",
            "transition": "wipe",
            "transition_ms": 650,
            "notes": "Phase 6 round-trip slide.",
            "elements": [
                {
                    "id": "eq_1",
                    "kind": "equation",
                    "x": 12,
                    "y": 14,
                    "w": 42,
                    "h": 18,
                    "z": 1,
                    "text": "E = mc²",
                    "font_size": 28,
                },
                {
                    "id": "med_1",
                    "kind": "media",
                    "x": 58,
                    "y": 14,
                    "w": 34,
                    "h": 28,
                    "z": 2,
                    "media_kind": "video",
                    "title": "Product Walkthrough",
                    "filename": "demo_clip.mp4",
                    "autoplay": True,
                    "loop": True,
                },
                {
                    "id": "shp_mp",
                    "kind": "shape",
                    "x": 20,
                    "y": 54,
                    "w": 24,
                    "h": 16,
                    "z": 3,
                    "shape_kind": "rounded",
                    "text": "Animated Node",
                    "motion_path": {"kind": "arc", "dxPct": 24, "dyPct": -12},
                },
            ],
        }
    ]

    r_create = client.post(
        "/api/decks",
        json={"title": "Phase 6 PPTX Parity", "theme_preset": "juno_night", "slides": slides},
    )
    assert r_create.status_code == 201
    deck = r_create.json()["deck"]
    assert deck["slides"][0]["transition"] == "wipe"
    by_id = {e["id"]: e for e in deck["slides"][0]["elements"]}
    assert by_id["eq_1"]["kind"] == "equation"
    assert by_id["eq_1"]["text"] == "E = mc²"
    assert by_id["med_1"]["kind"] == "media"
    assert by_id["med_1"]["filename"] == "demo_clip.mp4"
    assert by_id["shp_mp"]["motion_path"] == {"kind": "arc", "dxPct": 24.0, "dyPct": -12.0}

    r_exp = client.get(f"/api/decks/{deck['id']}/export")
    assert r_exp.status_code == 200
    assert r_exp.content[:2] == b"PK"

    prs = Presentation(io.BytesIO(r_exp.content))
    assert len(prs.slides) == 1
    slide_xml = prs.slides[0]._element.xml
    ET.fromstring(slide_xml)
    assert "E = mc²" in slide_xml
    assert "LOCAL VIDEO" in slide_xml
    assert "media/demo_clip.mp4" in slide_xml
    assert "juno:motionPath=arc:24.0:-12.0" in slide_xml

    # Re-import exported .pptx to confirm clean round-trip
    r_imp = client.post(
        "/api/decks/import",
        files={
            "file": (
                "phase6_roundtrip.pptx",
                r_exp.content,
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
        },
    )
    assert r_imp.status_code == 201
    assert len(r_imp.json()["deck"]["slides"]) == 1



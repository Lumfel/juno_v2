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

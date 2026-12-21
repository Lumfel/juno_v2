"""Tests for shared Word & Slides upgrades: OS System Fonts, Template Gallery, and Curated Color Palettes."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core.system_fonts import _clean_font_family_name, list_system_fonts

ROOT = Path(__file__).resolve().parents[1]


def test_system_fonts_normalization_and_api(tmp_path: Path):
    # Registry display-name normalization strips (TrueType)/weight suffixes & splits TTC families
    assert _clean_font_family_name("Segoe UI Bold Italic (TrueType)") == ["Segoe UI"]
    assert _clean_font_family_name("Cambria & Cambria Math (TrueType)") == ["Cambria", "Cambria Math"]
    assert _clean_font_family_name("Cascadia Code SemiBold (TrueType)") == ["Cascadia Code"]
    assert _clean_font_family_name("@MS Gothic (TrueType)") == []

    direct = list_system_fonts()
    assert direct["used_ai"] is False
    assert direct["count"] == len(direct["fonts"])
    assert direct["count"] >= 10
    # Sorted case-insensitively and unique
    lows = [f.lower() for f in direct["fonts"]]
    assert len(lows) == len(set(lows))
    assert lows == sorted(lows)

    app = create_app(mode="web", db_path=tmp_path / "fonts_api.db", music_dir=tmp_path / "music")
    client = TestClient(app)
    res = client.get("/api/system/fonts")
    assert res.status_code == 200
    body = res.json()
    assert body["used_ai"] is False
    assert body["count"] >= 10
    assert isinstance(body["fonts"], list)


def test_shared_template_gallery_color_palettes_and_font_picker_wired():
    tpl_src = (ROOT / "frontend" / "src" / "components" / "shared" / "TemplateGalleryStrip.svelte").read_text(encoding="utf-8")
    for word_tpl in (
        "Blank document",
        "Resume (Adjacency)",
        "Formal letter",
        "Newsletter (2-column)",
        "Color block resume",
        "Project brief",
    ):
        assert word_tpl in tpl_src

    for slides_tpl in (
        "Blank deck",
        "Minimal pitch",
        "Academic defense",
        "Data executive",
        "Editorial lookbook",
        "Dark keynote",
    ):
        assert slides_tpl in tpl_src

    pal_src = (ROOT / "frontend" / "src" / "components" / "shared" / "ColorPalettePicker.svelte").read_text(encoding="utf-8")
    for pal_name in (
        "Classic Office",
        "Midnight Navy",
        "Editorial Warm",
        "Forest Sage",
        "Monochrome Slate",
        "Vibrant Accent",
    ):
        assert pal_name in pal_src
    assert 'type="color"' in pal_src

    word_rib = (ROOT / "frontend" / "src" / "components" / "word" / "WordRibbon.svelte").read_text(encoding="utf-8")
    assert "FontFamilyPicker" in word_rib
    assert "ColorPalettePicker" in word_rib
    assert "TemplateGalleryStrip" in word_rib

    slides_src = (ROOT / "frontend" / "src" / "components" / "SlidesStudioView.svelte").read_text(encoding="utf-8")
    assert "FontFamilyPicker" in slides_src
    assert "ColorPalettePicker" in slides_src
    assert "TemplateGalleryStrip" in slides_src

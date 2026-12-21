"""Unit & integration tests for backend.core.gallery and backend.api.gallery."""

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from backend.api import create_app


def _make_png(width: int, height: int, color: tuple[int, int, int] = (11, 114, 168)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_gallery_file_backed_crud_and_static_serving(tmp_path: Path):
    for mode in ("web", "desktop"):
        gallery_dir = tmp_path / f"gallery_{mode}"
        app = create_app(
            mode=mode,
            db_path=tmp_path / f"juno_{mode}.db",
            music_dir=tmp_path / f"music_{mode}",
            gallery_dir=gallery_dir,
        )
        client = TestClient(app)

        # Initial state: empty user items + Swiss defaults
        init = client.get("/api/gallery")
        assert init.status_code == 200
        body = init.json()
        assert body["items"] == []
        assert body["settings"]["atmosphere"] == "swiss_white"
        assert body["settings"]["marble_style"] == "CARRARA"
        assert body["settings"]["default_mode"] == "ORBIT"

        # Upload wide 2560x1440 landscape artwork
        wide_bytes = _make_png(2560, 1440, (227, 6, 19))
        up_wide = client.post(
            "/api/gallery",
            files={"file": ("horizon_wide.png", wide_bytes, "image/png")},
            data={"title": "HORIZON STUDY", "year": "2026", "room": "01"},
        )
        assert up_wide.status_code == 201
        wide_item = up_wide.json()["item"]
        assert wide_item["title"] == "HORIZON STUDY"
        assert wide_item["width"] == 2560
        assert wide_item["height"] == 1440
        assert wide_item["room"] == "01"
        assert (gallery_dir / wide_item["filename"]).is_file()

        # Upload tall 1223x2700 vertical artwork
        tall_bytes = _make_png(1223, 2700, (10, 19, 41))
        up_tall = client.post(
            "/api/gallery",
            files={"file": ("monolith_tall.png", tall_bytes, "image/png")},
            data={"title": "MONOLITH VERTICAL", "year": "2025", "room": "02"},
        )
        assert up_tall.status_code == 201
        tall_item = up_tall.json()["item"]
        assert tall_item["width"] == 1223
        assert tall_item["height"] == 2700
        assert (gallery_dir / tall_item["filename"]).is_file()

        # Static `/gallery/{filename}` serves exact file bytes
        served = client.get(wide_item["url"])
        assert served.status_code == 200
        assert served.content == wide_bytes

        # Room filter query
        r02 = client.get("/api/gallery", params={"room": "02"}).json()["items"]
        assert len(r02) == 1 and r02[0]["id"] == tall_item["id"]

        # PATCH metadata (`title`, `year`, `room`)
        patched = client.patch(
            f"/api/gallery/{wide_item['id']}",
            json={"title": "HORIZON STUDY II", "year": "2027", "room": "03"},
        )
        assert patched.status_code == 200
        assert patched.json()["item"]["title"] == "HORIZON STUDY II"
        assert patched.json()["item"]["room"] == "03"

        # DELETE removes BOTH SQLite row AND file on disk
        deleted = client.delete(f"/api/gallery/{wide_item['id']}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
        assert not (gallery_dir / wide_item["filename"]).exists()
        assert len(client.get("/api/gallery").json()["items"]) == 1


def test_gallery_settings_persistence_and_reset(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "settings.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    patch_res = client.patch(
        "/api/gallery/settings",
        json={
            "atmosphere": "match_theme",
            "zen_mode": True,
            "show_samples": False,
            "raytrace_enabled": False,
            "reflect_strength": 85,
            "marble_roughness": 32,
            "floor_visible": True,
            "marble_style": "NERO",
            "fabric_strength": 135,
            "base_fov": 52,
            "default_mode": "WARP",
            "room_names": {"01": "STUDIO ARCHIVE", "04": "TYPOGRAPHY LAB"},
        },
    )
    assert patch_res.status_code == 200
    s = patch_res.json()["settings"]
    assert s["atmosphere"] == "match_theme"
    assert s["zen_mode"] is True
    assert s["show_samples"] is False
    assert s["raytrace_enabled"] is False
    assert s["reflect_strength"] == 85
    assert s["marble_roughness"] == 32
    assert s["marble_style"] == "NERO"
    assert s["fabric_strength"] == 135
    assert s["base_fov"] == 52
    assert s["default_mode"] == "WARP"
    assert s["room_names"]["01"] == "STUDIO ARCHIVE"
    assert s["room_names"]["04"] == "TYPOGRAPHY LAB"
    assert s["room_names"]["02"] == "RAUM 02 · SKULPTUREN"

    # Reset restores Swiss defaults cleanly
    reset_res = client.patch("/api/gallery/settings", json={"reset": True})
    assert reset_res.status_code == 200
    rs = reset_res.json()["settings"]
    assert rs["atmosphere"] == "swiss_white"
    assert rs["marble_style"] == "CARRARA"
    assert rs["default_mode"] == "ORBIT"
    assert rs["show_samples"] is True


def test_gallery_rejects_invalid_image_upload(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "invalid.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    bad = client.post(
        "/api/gallery",
        files={"file": ("fake.png", b"not an image at all", "image/png")},
        data={"title": "BAD", "room": "01"},
    )
    assert bad.status_code == 400
    assert list((tmp_path / "gallery").iterdir()) == []

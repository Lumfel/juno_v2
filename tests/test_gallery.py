"""Unit & integration tests for backend.core.gallery and backend.api.gallery."""

import io
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from backend.api import create_app
from backend.core.db import JunoDatabase
from backend.core.gallery import (
    CLOSET_ROOM,
    DEFAULT_GALLERY_SETTINGS,
    VALID_SPATIAL_MODES,
    GalleryService,
)


def _make_png(width: int, height: int, color: tuple[int, int, int] = (11, 114, 168)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_gallery_file_backed_crud_descriptions_and_static_serving(tmp_path: Path):
    for mode in ("web", "desktop"):
        gallery_dir = tmp_path / f"gallery_{mode}"
        app = create_app(
            mode=mode,
            db_path=tmp_path / f"juno_{mode}.db",
            music_dir=tmp_path / f"music_{mode}",
            gallery_dir=gallery_dir,
        )
        client = TestClient(app)

        # Initial state: empty user items, 4 default rooms, and upgraded defaults
        init = client.get("/api/gallery")
        assert init.status_code == 200
        body = init.json()
        assert body["items"] == []
        assert [r["code"] for r in body["rooms"]] == ["01", "02", "03", "04"]
        assert body["settings"]["atmosphere"] == "juno_theme"
        assert body["settings"]["raytrace_enabled"] is False
        assert body["settings"]["sketch_placard_enabled"] is False
        assert body["settings"]["lod_enabled"] is True
        assert body["settings"]["midline_inches"] == 57
        assert body["settings"]["marble_style"] == "CARRARA"
        assert body["settings"]["default_mode"] == "ORBIT"

        # Upload wide 2560x1440 landscape artwork with description
        wide_bytes = _make_png(2560, 1440, (227, 6, 19))
        up_wide = client.post(
            "/api/gallery",
            files={"file": ("horizon_wide.png", wide_bytes, "image/png")},
            data={
                "title": "HORIZON STUDY",
                "year": "2026",
                "description": "Oil and pigment study on linen.",
                "room": "01",
            },
        )
        assert up_wide.status_code == 201
        wide_item = up_wide.json()["item"]
        assert wide_item["title"] == "HORIZON STUDY"
        assert wide_item["description"] == "Oil and pigment study on linen."
        assert wide_item["width"] == 2560
        assert wide_item["height"] == 1440
        assert wide_item["room"] == "01"
        assert (gallery_dir / wide_item["filename"]).is_file()

        # Upload tall 1223x2700 vertical artwork directly into CLOSET
        tall_bytes = _make_png(1223, 2700, (10, 19, 41))
        up_tall = client.post(
            "/api/gallery",
            files={"file": ("monolith_tall.png", tall_bytes, "image/png")},
            data={"title": "MONOLITH VERTICAL", "year": "2025", "room": CLOSET_ROOM},
        )
        assert up_tall.status_code == 201
        tall_item = up_tall.json()["item"]
        assert tall_item["width"] == 1223
        assert tall_item["height"] == 2700
        assert tall_item["room"] == CLOSET_ROOM
        assert tall_item["description"] == ""
        assert (gallery_dir / tall_item["filename"]).is_file()

        # Static `/gallery/{filename}` serves exact file bytes
        served = client.get(wide_item["url"])
        assert served.status_code == 200
        assert served.content == wide_bytes

        # Room filter query works for both CLOSET and numbered rooms
        closet_items = client.get("/api/gallery", params={"room": CLOSET_ROOM}).json()["items"]
        assert len(closet_items) == 1 and closet_items[0]["id"] == tall_item["id"]

        # PATCH metadata (`title`, `year`, `description`, `room`) room-to-room and to CLOSET
        patched = client.patch(
            f"/api/gallery/{wide_item['id']}",
            json={
                "title": "HORIZON STUDY II",
                "year": "2027",
                "description": "Revised curatorial note for Room 03.",
                "room": "03",
            },
        )
        assert patched.status_code == 200
        assert patched.json()["item"]["title"] == "HORIZON STUDY II"
        assert patched.json()["item"]["description"] == "Revised curatorial note for Room 03."
        assert patched.json()["item"]["room"] == "03"

        moved_to_closet = client.patch(
            f"/api/gallery/{wide_item['id']}",
            json={"room": CLOSET_ROOM, "description": ""},
        )
        assert moved_to_closet.status_code == 200
        assert moved_to_closet.json()["item"]["room"] == CLOSET_ROOM
        assert moved_to_closet.json()["item"]["description"] == ""

        # DELETE removes BOTH SQLite row AND file on disk
        deleted = client.delete(f"/api/gallery/{wide_item['id']}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
        assert not (gallery_dir / wide_item["filename"]).exists()
        assert len(client.get("/api/gallery").json()["items"]) == 1


def test_gallery_dynamic_rooms_crud_and_safe_closet_reassignment(tmp_path: Path):
    gallery_dir = tmp_path / "gallery"
    app = create_app(
        mode="web",
        db_path=tmp_path / "rooms.db",
        music_dir=tmp_path / "music",
        gallery_dir=gallery_dir,
    )
    client = TestClient(app)

    # List default rooms
    res = client.get("/api/gallery/rooms")
    assert res.status_code == 200
    assert [r["code"] for r in res.json()["rooms"]] == ["01", "02", "03", "04"]

    # Create auto-numbered room -> '05'
    created = client.post("/api/gallery/rooms", json={"name": "RAUM 05 · ATELIER"})
    assert created.status_code == 201
    room05 = created.json()["room"]
    assert room05["code"] == "05"
    assert room05["name"] == "RAUM 05 · ATELIER"

    # Create custom-coded room -> 'WING-A'
    created_custom = client.post(
        "/api/gallery/rooms",
        json={"code": "wing-a", "name": "WEST WING · PHOTOGRAPHY"},
    )
    assert created_custom.status_code == 201
    assert created_custom.json()["room"]["code"] == "WING-A"

    # Reserved CLOSET code and duplicate codes are rejected
    assert client.post("/api/gallery/rooms", json={"code": "CLOSET", "name": "Nope"}).status_code == 400
    assert client.post("/api/gallery/rooms", json={"code": "05", "name": "Dup"}).status_code == 400

    # Rename room 05
    renamed = client.patch("/api/gallery/rooms/05", json={"name": "RAUM 05 · ARCHIVE"})
    assert renamed.status_code == 200
    assert renamed.json()["room"]["name"] == "RAUM 05 · ARCHIVE"
    assert client.get("/api/gallery").json()["settings"]["room_names"]["05"] == "RAUM 05 · ARCHIVE"

    # Upload an artwork into custom room '05' and move another into 'WING-A'
    up1 = client.post(
        "/api/gallery",
        files={"file": ("study1.png", _make_png(800, 600), "image/png")},
        data={"title": "STUDY ONE", "room": "05", "description": "Stored in custom room 05."},
    )
    assert up1.status_code == 201
    item1 = up1.json()["item"]
    assert item1["room"] == "05"

    # Delete room '05' -> artwork MUST NOT be deleted; must be reassigned to CLOSET
    del_res = client.delete("/api/gallery/rooms/05")
    assert del_res.status_code == 200
    del_body = del_res.json()
    assert del_body["deleted"] is True
    assert del_body["code"] == "05"
    assert del_body["reassigned_to_closet"] == 1
    assert "05" not in [r["code"] for r in del_body["rooms"]]

    # Verify artwork & file still exist and are now in CLOSET
    assert (gallery_dir / item1["filename"]).is_file()
    closet_items = client.get("/api/gallery", params={"room": CLOSET_ROOM}).json()["items"]
    assert len(closet_items) == 1
    assert closet_items[0]["id"] == item1["id"]
    assert closet_items[0]["room"] == CLOSET_ROOM
    assert closet_items[0]["description"] == "Stored in custom room 05."

    # Cannot delete CLOSET or non-existent room
    assert client.delete("/api/gallery/rooms/CLOSET").status_code == 400
    assert client.delete("/api/gallery/rooms/NO_SUCH_ROOM").status_code == 404

    # Cannot delete the last remaining 3D room
    for code in ("02", "03", "04", "WING-A"):
        assert client.delete(f"/api/gallery/rooms/{code}").status_code == 200
    assert client.delete("/api/gallery/rooms/01").status_code == 400


def test_gallery_idempotent_migration_from_legacy_schema(tmp_path: Path):
    """Existing SQLite DBs with legacy `CHECK (room IN ('01'..'04'))` and no `description` column
    must migrate safely and idempotently without losing artworks."""
    db_path = tmp_path / "legacy.db"
    gallery_dir = tmp_path / "gallery"
    gallery_dir.mkdir(parents=True, exist_ok=True)
    db = JunoDatabase(db_path)

    with db.transaction() as conn:
        conn.executescript(
            """
            CREATE TABLE gallery_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                year TEXT NOT NULL DEFAULT '',
                room TEXT NOT NULL DEFAULT '01' CHECK (room IN ('01', '02', '03', '04')),
                filename TEXT NOT NULL UNIQUE,
                width INTEGER NOT NULL CHECK (width > 0),
                height INTEGER NOT NULL CHECK (height > 0),
                created_at TEXT NOT NULL
            );
            INSERT INTO gallery_items (title, year, room, filename, width, height, created_at)
            VALUES ('LEGACY WORK', '2024', '02', 'legacy_01.png', 1200, 900, '2024-01-01T00:00:00Z');
            """
        )

    # First init runs migration; second init verifies idempotency
    svc = GalleryService(db, gallery_dir=gallery_dir)
    svc = GalleryService(db, gallery_dir=gallery_dir)

    items = svc.list_items()
    assert len(items) == 1
    assert items[0]["title"] == "LEGACY WORK"
    assert items[0]["description"] == ""
    assert items[0]["room"] == "02"

    # Migrated table now accepts 'CLOSET', custom rooms, and descriptions
    custom_room = svc.create_room("SCULPTURE HALL", code="HALL")
    updated = svc.update_item(
        items[0]["id"],
        room=custom_room["code"],
        description="Migrated artwork description.",
    )
    assert updated is not None
    assert updated["room"] == "HALL"
    assert updated["description"] == "Migrated artwork description."

    in_closet = svc.update_item(items[0]["id"], room=CLOSET_ROOM)
    assert in_closet is not None
    assert in_closet["room"] == CLOSET_ROOM

    # Verify schema no longer has legacy room IN check
    with sqlite3.connect(db_path) as raw_conn:
        sql = raw_conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='gallery_items'"
        ).fetchone()[0]
    assert "room IN (" not in sql
    assert "description" in sql


def test_gallery_settings_persistence_validation_and_reset(tmp_path: Path):
    app = create_app(
        mode="web",
        db_path=tmp_path / "settings.db",
        music_dir=tmp_path / "music",
        gallery_dir=tmp_path / "gallery",
    )
    client = TestClient(app)

    # Verify all 5 classic + 4 museum layouts are accepted
    expected_modes = ("ORBIT", "PINCH", "SOLID", "FAN", "WARP", "MASP", "LOUVRE", "ORANGERIE", "BARNES")
    assert VALID_SPATIAL_MODES == expected_modes
    for mode_name in expected_modes:
        r = client.patch("/api/gallery/settings", json={"default_mode": mode_name})
        assert r.status_code == 200
        assert r.json()["settings"]["default_mode"] == mode_name

    # Reject invalid spatial mode and invalid midline_inches
    assert client.patch("/api/gallery/settings", json={"default_mode": "UNKNOWN_LAYOUT"}).status_code == 422
    assert client.patch("/api/gallery/settings", json={"midline_inches": 58}).status_code == 422

    patch_res = client.patch(
        "/api/gallery/settings",
        json={
            "atmosphere": "museum_warm",
            "zen_mode": True,
            "show_samples": False,
            "sketch_placard_enabled": True,
            "raytrace_enabled": True,
            "lod_enabled": False,
            "midline_inches": 60,
            "reflect_strength": 85,
            "marble_roughness": 32,
            "floor_visible": True,
            "marble_style": "NERO",
            "fabric_strength": 135,
            "base_fov": 52,
            "default_mode": "MASP",
            "room_names": {"01": "STUDIO ARCHIVE", "04": "TYPOGRAPHY LAB"},
        },
    )
    assert patch_res.status_code == 200
    s = patch_res.json()["settings"]
    assert s["atmosphere"] == "museum_warm"
    assert s["zen_mode"] is True
    assert s["show_samples"] is False
    assert s["sketch_placard_enabled"] is True
    assert s["raytrace_enabled"] is True
    assert s["lod_enabled"] is False
    assert s["midline_inches"] == 60
    assert s["reflect_strength"] == 85
    assert s["marble_roughness"] == 32
    assert s["marble_style"] == "NERO"
    assert s["fabric_strength"] == 135
    assert s["base_fov"] == 52
    assert s["default_mode"] == "MASP"
    assert s["room_names"]["01"] == "STUDIO ARCHIVE"
    assert s["room_names"]["04"] == "TYPOGRAPHY LAB"
    assert s["room_names"]["02"] == "RAUM 02 · SKULPTUREN"

    # Reset restores upgraded defaults cleanly
    reset_res = client.patch("/api/gallery/settings", json={"reset": True})
    assert reset_res.status_code == 200
    rs = reset_res.json()["settings"]
    assert rs["atmosphere"] == DEFAULT_GALLERY_SETTINGS["atmosphere"] == "juno_theme"
    assert rs["raytrace_enabled"] is False
    assert rs["sketch_placard_enabled"] is False
    assert rs["lod_enabled"] is True
    assert rs["midline_inches"] == 57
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

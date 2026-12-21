"""File-backed 3D Swiss Art Gallery storage & sub-settings persistence for Juno v2.

Enforces rules.md & phase.md:
- Stores uploaded artwork images as files in `G:\\june\\juno_v2\\gallery\\` (NEVER as SQLite blobs).
- Stores artwork metadata (`id`, `title`, `year`, `room`, `filename`, `width`, `height`, `created_at`)
  and persisted Gallery sub-settings in `G:\\june\\juno_v2\\data\\juno.db`.
- Validates uploaded images with Pillow and records exact natural dimensions to preserve
  any aspect ratio (including 2560x1440 landscapes and 1223x2700 tall verticals).
"""

from __future__ import annotations

import copy
import io
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from PIL import Image, ImageOps, UnidentifiedImageError

from .db import JunoDatabase, utc_now_iso

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_GALLERY_DIR = ROOT_DIR / "gallery"

VALID_ROOMS = ("01", "02", "03", "04")
VALID_ATMOSPHERES = ("swiss_white", "match_theme")
VALID_MARBLE_STYLES = ("CARRARA", "TRAVERTINE", "NERO")
VALID_SPATIAL_MODES = ("ORBIT", "PINCH", "SOLID", "FAN", "WARP")

_FORMAT_TO_EXT: dict[str, str] = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "WEBP": ".webp",
    "GIF": ".gif",
    "BMP": ".bmp",
}

GALLERY_SETTINGS_KEY = "gallery_settings"

DEFAULT_GALLERY_SETTINGS: dict[str, Any] = {
    # Atmosphere & Display
    "atmosphere": "swiss_white",
    "zen_mode": False,
    "show_samples": True,
    # Ray-Traced Reflection & Floor
    "raytrace_enabled": True,
    "reflect_strength": 68,
    "marble_roughness": 18,
    "floor_visible": True,
    "marble_style": "CARRARA",
    # Physics & Optics
    "fabric_strength": 100,
    "base_fov": 44,
    "default_mode": "ORBIT",
    # Rooms
    "room_names": {
        "01": "RAUM 01 · KONSTRUKTIVE KUNST",
        "02": "RAUM 02 · SKULPTUREN",
        "03": "RAUM 03 · MINIMALISMUS",
        "04": "RAUM 04 · GRAFIK & TYPOGRAFIE",
    },
}

GALLERY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS gallery_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    year TEXT NOT NULL DEFAULT '',
    room TEXT NOT NULL DEFAULT '01' CHECK (room IN ('01', '02', '03', '04')),
    filename TEXT NOT NULL UNIQUE,
    width INTEGER NOT NULL CHECK (width > 0),
    height INTEGER NOT NULL CHECK (height > 0),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_gallery_room ON gallery_items(room, id);
"""


def _clamp_int(value: Any, lo: int, hi: int, name: str) -> int:
    try:
        num = int(round(float(value)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an integer between {lo} and {hi}.") from exc
    return max(lo, min(hi, num))


class GalleryService:
    """Manages file-backed 3D Gallery artworks and persisted sub-settings."""

    def __init__(
        self,
        db: JunoDatabase,
        gallery_dir: str | Path = DEFAULT_GALLERY_DIR,
    ) -> None:
        self.db = db
        self.gallery_dir = Path(gallery_dir)
        self.gallery_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self.db.transaction() as conn:
            conn.executescript(GALLERY_SCHEMA_SQL)
        if self.db.get_setting(GALLERY_SETTINGS_KEY, None) is None:
            self.db.set_setting(GALLERY_SETTINGS_KEY, copy.deepcopy(DEFAULT_GALLERY_SETTINGS))

    @staticmethod
    def _decorate_item(row: dict[str, Any]) -> dict[str, Any]:
        return {
            **row,
            "url": f"/gallery/{quote(str(row['filename']))}",
        }

    # ------------------------------------------------------------------
    # Artworks CRUD (file-backed in G:\june\juno_v2\gallery\)
    # ------------------------------------------------------------------
    def list_items(self, *, room: str | None = None) -> list[dict[str, Any]]:
        if room is not None and room not in VALID_ROOMS:
            raise ValueError(f"Invalid room '{room}'. Expected one of {VALID_ROOMS}.")
        with self.db.transaction() as conn:
            if room is not None:
                rows = conn.execute(
                    "SELECT * FROM gallery_items WHERE room = ? ORDER BY id ASC",
                    (room,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM gallery_items ORDER BY id ASC").fetchall()
            return [self._decorate_item(dict(r)) for r in rows]

    def get_item(self, item_id: int) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM gallery_items WHERE id = ?", (item_id,)).fetchone()
            return self._decorate_item(dict(row)) if row is not None else None

    def upload_artwork(
        self,
        image_bytes: bytes,
        original_filename: str,
        *,
        title: str = "",
        year: str = "",
        room: str = "01",
    ) -> dict[str, Any]:
        if not image_bytes:
            raise ValueError("Uploaded image file is empty.")

        clean_room = (room or "01").strip()
        if clean_room not in VALID_ROOMS:
            raise ValueError(f"Invalid room '{clean_room}'. Expected one of {VALID_ROOMS}.")

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                img.verify()
            with Image.open(io.BytesIO(image_bytes)) as img:
                fmt = (img.format or "").upper()
                if fmt not in _FORMAT_TO_EXT:
                    raise ValueError(f"Unsupported image format '{fmt or 'unknown'}'. Use PNG, JPG, or WEBP.")
                transposed = ImageOps.exif_transpose(img)
                width, height = transposed.size
        except UnidentifiedImageError as exc:
            raise ValueError("Uploaded file is not a valid image.") from exc

        ext = _FORMAT_TO_EXT[fmt]
        safe_filename = f"art_{uuid.uuid4().hex[:12]}{ext}"
        dest_path = (self.gallery_dir / safe_filename).resolve()
        if self.gallery_dir.resolve() not in dest_path.parents:
            raise ValueError("Invalid target gallery path.")

        clean_title = title.strip()[:64]
        if not clean_title:
            stem = Path(original_filename or "UNTITLED STUDY").stem
            clean_title = " ".join(stem.replace("_", " ").replace("-", " ").split()).upper()[:64] or "UNTITLED STUDY"
        clean_year = (year.strip() or str(datetime.now().year))[:8]
        now = utc_now_iso()

        dest_path.write_bytes(image_bytes)
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO gallery_items (title, year, room, filename, width, height, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (clean_title, clean_year, clean_room, safe_filename, int(width), int(height), now),
                )
                row = conn.execute("SELECT * FROM gallery_items WHERE id = ?", (cur.lastrowid,)).fetchone()
                return self._decorate_item(dict(row))
        except Exception:
            dest_path.unlink(missing_ok=True)
            raise

    def update_item(
        self,
        item_id: int,
        *,
        title: str | None = None,
        year: str | None = None,
        room: str | None = None,
    ) -> dict[str, Any] | None:
        updates: dict[str, Any] = {}
        if title is not None:
            cleaned = title.strip()[:64]
            if not cleaned:
                raise ValueError("title cannot be empty.")
            updates["title"] = cleaned
        if year is not None:
            updates["year"] = year.strip()[:8]
        if room is not None:
            clean_room = room.strip()
            if clean_room not in VALID_ROOMS:
                raise ValueError(f"Invalid room '{clean_room}'. Expected one of {VALID_ROOMS}.")
            updates["room"] = clean_room

        if not updates:
            return self.get_item(item_id)

        assignments = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [item_id]
        with self.db.transaction() as conn:
            cur = conn.execute(f"UPDATE gallery_items SET {assignments} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM gallery_items WHERE id = ?", (item_id,)).fetchone()
            return self._decorate_item(dict(row))

    def delete_item(self, item_id: int) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT filename FROM gallery_items WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                return False
            filename = str(row["filename"])
            conn.execute("DELETE FROM gallery_items WHERE id = ?", (item_id,))

        candidate = (self.gallery_dir / filename).resolve()
        if candidate.is_file() and self.gallery_dir.resolve() in candidate.parents:
            candidate.unlink(missing_ok=True)
        return True

    # ------------------------------------------------------------------
    # Persisted Gallery Sub-Settings (stored in data/juno.db)
    # ------------------------------------------------------------------
    def get_settings(self) -> dict[str, Any]:
        stored = self.db.get_setting(GALLERY_SETTINGS_KEY, None)
        merged = copy.deepcopy(DEFAULT_GALLERY_SETTINGS)
        if isinstance(stored, dict):
            for k, v in stored.items():
                if k == "room_names" and isinstance(v, dict):
                    for r in VALID_ROOMS:
                        if isinstance(v.get(r), str) and v[r].strip():
                            merged["room_names"][r] = v[r].strip()[:64]
                elif k in merged:
                    merged[k] = v
        return merged

    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        current = self.get_settings()

        if "atmosphere" in patch and patch["atmosphere"] is not None:
            val = str(patch["atmosphere"])
            if val not in VALID_ATMOSPHERES:
                raise ValueError(f"Invalid atmosphere '{val}'.")
            current["atmosphere"] = val

        for bool_key in ("zen_mode", "show_samples", "raytrace_enabled", "floor_visible"):
            if bool_key in patch and patch[bool_key] is not None:
                current[bool_key] = bool(patch[bool_key])

        if "reflect_strength" in patch and patch["reflect_strength"] is not None:
            current["reflect_strength"] = _clamp_int(patch["reflect_strength"], 0, 100, "reflect_strength")

        if "marble_roughness" in patch and patch["marble_roughness"] is not None:
            current["marble_roughness"] = _clamp_int(patch["marble_roughness"], 0, 100, "marble_roughness")

        if "marble_style" in patch and patch["marble_style"] is not None:
            val = str(patch["marble_style"]).upper()
            if val not in VALID_MARBLE_STYLES:
                raise ValueError(f"Invalid marble_style '{val}'.")
            current["marble_style"] = val

        if "fabric_strength" in patch and patch["fabric_strength"] is not None:
            current["fabric_strength"] = _clamp_int(patch["fabric_strength"], 0, 150, "fabric_strength")

        if "base_fov" in patch and patch["base_fov"] is not None:
            current["base_fov"] = _clamp_int(patch["base_fov"], 36, 60, "base_fov")

        if "default_mode" in patch and patch["default_mode"] is not None:
            val = str(patch["default_mode"]).upper()
            if val not in VALID_SPATIAL_MODES:
                raise ValueError(f"Invalid default_mode '{val}'.")
            current["default_mode"] = val

        if "room_names" in patch and isinstance(patch["room_names"], dict):
            next_rooms = dict(current["room_names"])
            for r in VALID_ROOMS:
                if r in patch["room_names"] and isinstance(patch["room_names"][r], str):
                    cleaned = patch["room_names"][r].strip()[:64]
                    if cleaned:
                        next_rooms[r] = cleaned
            current["room_names"] = next_rooms

        self.db.set_setting(GALLERY_SETTINGS_KEY, current)
        return current

    def reset_settings(self) -> dict[str, Any]:
        defaults = copy.deepcopy(DEFAULT_GALLERY_SETTINGS)
        self.db.set_setting(GALLERY_SETTINGS_KEY, defaults)
        return defaults

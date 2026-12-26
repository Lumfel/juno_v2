"""File-backed 3D Art Gallery storage, dynamic rooms & sub-settings persistence for Juno v2.

Enforces rules.md & phase.md:
- Stores uploaded artwork images as files in `gallery/` (NEVER as SQLite blobs).
- Stores artwork metadata (`id`, `title`, `year`, `description`, `room`, `filename`,
  `width`, `height`, `created_at`), dynamic `gallery_rooms`, and persisted Gallery
  sub-settings in `data/juno.db`.
- Validates uploaded images with Pillow and records exact natural dimensions to preserve
  any aspect ratio (including 2560x1440 landscapes and 1223x2700 tall verticals).
"""

from __future__ import annotations

import copy
import io
import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from PIL import Image, ImageOps, UnidentifiedImageError

from .db import JunoDatabase, utc_now_iso

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_GALLERY_DIR = ROOT_DIR / "gallery"

CLOSET_ROOM = "CLOSET"
VALID_ROOMS = ("01", "02", "03", "04")  # Legacy default room codes

DEFAULT_ROOMS: tuple[tuple[str, str, int], ...] = (
    ("01", "RAUM 01 · KONSTRUKTIVE KUNST", 1),
    ("02", "RAUM 02 · SKULPTUREN", 2),
    ("03", "RAUM 03 · MINIMALISMUS", 3),
    ("04", "RAUM 04 · GRAFIK & TYPOGRAFIE", 4),
)

VALID_ATMOSPHERES = (
    "juno_theme",
    "swiss_white",
    "museum_warm",
    "louvre_stone",
    "dark_gallery",
    "match_theme",
)
VALID_MARBLE_STYLES = ("CARRARA", "TRAVERTINE", "NERO")
VALID_SPATIAL_MODES = (
    "ORBIT",
    "PINCH",
    "SOLID",
    "FAN",
    "WARP",
    "MASP",
    "LOUVRE",
    "ORANGERIE",
    "BARNES",
)
VALID_MIDLINE_INCHES = (57, 60)

_ROOM_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{0,23}$")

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
    "atmosphere": "juno_theme",
    "zen_mode": False,
    "show_samples": True,
    "sketch_placard_enabled": False,
    # Reflections, LOD & Floor
    "raytrace_enabled": False,
    "lod_enabled": True,
    "reflect_strength": 68,
    "marble_roughness": 18,
    "floor_visible": True,
    "marble_style": "CARRARA",
    # Curatorial Placement, Physics & Optics
    "midline_inches": 57,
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
    description TEXT NOT NULL DEFAULT '',
    room TEXT NOT NULL DEFAULT '01' CHECK (length(trim(room)) > 0),
    filename TEXT NOT NULL UNIQUE,
    width INTEGER NOT NULL CHECK (width > 0),
    height INTEGER NOT NULL CHECK (height > 0),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_gallery_room ON gallery_items(room, id);

CREATE TABLE IF NOT EXISTS gallery_rooms (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def _clamp_int(value: Any, lo: int, hi: int, name: str) -> int:
    try:
        num = int(round(float(value)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an integer between {lo} and {hi}.") from exc
    return max(lo, min(hi, num))


class GalleryService:
    """Manages file-backed 3D Gallery artworks, dynamic rooms, and persisted sub-settings."""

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
            self._migrate_gallery_items_table(conn)
            self._seed_default_rooms(conn)
        if self.db.get_setting(GALLERY_SETTINGS_KEY, None) is None:
            self.db.set_setting(GALLERY_SETTINGS_KEY, copy.deepcopy(DEFAULT_GALLERY_SETTINGS))

    def _migrate_gallery_items_table(self, conn: Any) -> None:
        """Idempotently migrate existing `gallery_items` tables:
        - Remove legacy `CHECK (room IN ('01', '02', '03', '04'))` so dynamic rooms & 'CLOSET' work.
        - Ensure `description TEXT NOT NULL DEFAULT ''` column exists.
        """
        meta = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'gallery_items'"
        ).fetchone()
        table_sql = str(meta["sql"] or "") if meta is not None else ""
        cols = {
            str(r["name"])
            for r in conn.execute("PRAGMA table_info(gallery_items)").fetchall()
        }
        has_description = "description" in cols
        has_legacy_room_check = "room IN (" in table_sql

        if has_legacy_room_check:
            desc_expr = "COALESCE(description, '')" if has_description else "''"
            conn.execute(
                """
                CREATE TABLE gallery_items_migrated (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    year TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    room TEXT NOT NULL DEFAULT '01' CHECK (length(trim(room)) > 0),
                    filename TEXT NOT NULL UNIQUE,
                    width INTEGER NOT NULL CHECK (width > 0),
                    height INTEGER NOT NULL CHECK (height > 0),
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                f"""
                INSERT INTO gallery_items_migrated
                    (id, title, year, description, room, filename, width, height, created_at)
                SELECT id, title, year, {desc_expr}, room, filename, width, height, created_at
                FROM gallery_items
                """
            )
            conn.execute("DROP TABLE gallery_items")
            conn.execute("ALTER TABLE gallery_items_migrated RENAME TO gallery_items")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_gallery_room ON gallery_items(room, id)")
        elif not has_description:
            conn.execute("ALTER TABLE gallery_items ADD COLUMN description TEXT NOT NULL DEFAULT ''")

    def _seed_default_rooms(self, conn: Any) -> None:
        count_row = conn.execute("SELECT COUNT(*) AS cnt FROM gallery_rooms").fetchone()
        if count_row is not None and int(count_row["cnt"]) > 0:
            return
        setting_row = conn.execute(
            "SELECT value FROM settings WHERE key = ?",
            (GALLERY_SETTINGS_KEY,),
        ).fetchone()
        stored_settings = None
        if setting_row is not None:
            try:
                stored_settings = json.loads(setting_row["value"])
            except (TypeError, ValueError):
                stored_settings = None
        stored_names = (
            stored_settings.get("room_names", {})
            if isinstance(stored_settings, dict) and isinstance(stored_settings.get("room_names"), dict)
            else {}
        )
        now = utc_now_iso()
        for code, default_name, order in DEFAULT_ROOMS:
            custom_name = stored_names.get(code)
            name = (
                custom_name.strip()[:64]
                if isinstance(custom_name, str) and custom_name.strip()
                else default_name
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO gallery_rooms (code, name, sort_order, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (code, name, order, now),
            )

    @staticmethod
    def _decorate_item(row: dict[str, Any]) -> dict[str, Any]:
        return {
            **row,
            "description": str(row.get("description") or ""),
            "url": f"/gallery/{quote(str(row['filename']))}",
        }

    def _valid_room_codes(self, conn: Any) -> set[str]:
        rows = conn.execute("SELECT code FROM gallery_rooms").fetchall()
        codes = {str(r["code"]) for r in rows}
        codes.add(CLOSET_ROOM)
        return codes

    def _normalize_and_validate_room(self, conn: Any, room: str) -> str:
        clean = (room or "").strip()
        if clean.upper() == CLOSET_ROOM:
            return CLOSET_ROOM
        valid = self._valid_room_codes(conn)
        if clean in valid:
            return clean
        upper = clean.upper()
        if upper in valid:
            return upper
        raise ValueError(f"Invalid room '{clean}'. Expected an existing room or '{CLOSET_ROOM}'.")

    def _sync_room_names_setting(self, conn: Any) -> None:
        """Keep `room_names` inside persisted gallery settings in sync with `gallery_rooms`
        within the caller's active SQLite transaction."""
        setting_row = conn.execute(
            "SELECT value FROM settings WHERE key = ?",
            (GALLERY_SETTINGS_KEY,),
        ).fetchone()
        if setting_row is None:
            return
        try:
            stored = json.loads(setting_row["value"])
        except (TypeError, ValueError):
            return
        if not isinstance(stored, dict):
            return
        rows = conn.execute(
            "SELECT code, name FROM gallery_rooms ORDER BY sort_order ASC, code ASC"
        ).fetchall()
        next_settings = copy.deepcopy(stored)
        next_settings["room_names"] = {str(r["code"]): str(r["name"]) for r in rows}
        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO settings (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (GALLERY_SETTINGS_KEY, json.dumps(next_settings), now),
        )

    # ------------------------------------------------------------------
    # Dynamic Rooms CRUD (`gallery_rooms`)
    # ------------------------------------------------------------------
    def list_rooms(self) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT code, name, sort_order, created_at FROM gallery_rooms ORDER BY sort_order ASC, code ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def create_room(self, name: str, *, code: str | None = None) -> dict[str, Any]:
        clean_name = (name or "").strip()[:64]
        if not clean_name:
            raise ValueError("Room name cannot be empty.")

        with self.db.transaction() as conn:
            existing_rows = conn.execute(
                "SELECT code, sort_order FROM gallery_rooms ORDER BY sort_order ASC, code ASC"
            ).fetchall()
            existing_codes = {str(r["code"]) for r in existing_rows}
            max_order = max((int(r["sort_order"]) for r in existing_rows), default=0)

            if code is not None and code.strip():
                clean_code = code.strip().upper()
                if clean_code == CLOSET_ROOM:
                    raise ValueError(f"Room code '{CLOSET_ROOM}' is reserved for non-3D storage.")
                if not _ROOM_CODE_RE.match(clean_code):
                    raise ValueError(
                        "Room code must be 1–24 uppercase alphanumeric, dash, or underscore characters."
                    )
                if clean_code in existing_codes:
                    raise ValueError(f"Room '{clean_code}' already exists.")
            else:
                numeric_codes = [int(c) for c in existing_codes if c.isdigit()]
                next_num = max(numeric_codes, default=0) + 1
                clean_code = f"{next_num:02d}"
                while clean_code in existing_codes:
                    next_num += 1
                    clean_code = f"{next_num:02d}"

            now = utc_now_iso()
            conn.execute(
                """
                INSERT INTO gallery_rooms (code, name, sort_order, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (clean_code, clean_name, max_order + 1, now),
            )
            row = conn.execute(
                "SELECT code, name, sort_order, created_at FROM gallery_rooms WHERE code = ?",
                (clean_code,),
            ).fetchone()
            self._sync_room_names_setting(conn)
            return dict(row)

    def rename_room(self, code: str, name: str) -> dict[str, Any] | None:
        clean_code = (code or "").strip().upper()
        if clean_code == CLOSET_ROOM:
            raise ValueError(f"Room '{CLOSET_ROOM}' cannot be renamed.")
        clean_name = (name or "").strip()[:64]
        if not clean_name:
            raise ValueError("Room name cannot be empty.")

        with self.db.transaction() as conn:
            cur = conn.execute(
                "UPDATE gallery_rooms SET name = ? WHERE code = ?",
                (clean_name, clean_code),
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute(
                "SELECT code, name, sort_order, created_at FROM gallery_rooms WHERE code = ?",
                (clean_code,),
            ).fetchone()
            self._sync_room_names_setting(conn)
            return dict(row)

    def delete_room(self, code: str) -> dict[str, Any] | None:
        clean_code = (code or "").strip().upper()
        if clean_code == CLOSET_ROOM:
            raise ValueError(f"Room '{CLOSET_ROOM}' is built-in storage and cannot be deleted.")

        with self.db.transaction() as conn:
            exists = conn.execute(
                "SELECT code FROM gallery_rooms WHERE code = ?",
                (clean_code,),
            ).fetchone()
            if exists is None:
                return None

            count_row = conn.execute("SELECT COUNT(*) AS cnt FROM gallery_rooms").fetchone()
            if count_row is not None and int(count_row["cnt"]) <= 1:
                raise ValueError("Cannot delete the last remaining 3D gallery room.")

            reassigned = conn.execute(
                "UPDATE gallery_items SET room = ? WHERE room = ?",
                (CLOSET_ROOM, clean_code),
            ).rowcount
            conn.execute("DELETE FROM gallery_rooms WHERE code = ?", (clean_code,))
            self._sync_room_names_setting(conn)
            return {
                "deleted": True,
                "code": clean_code,
                "reassigned_to_closet": int(reassigned),
            }

    # ------------------------------------------------------------------
    # Artworks CRUD (file-backed in gallery/)
    # ------------------------------------------------------------------
    def list_items(self, *, room: str | None = None) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            if room is not None:
                clean_room = self._normalize_and_validate_room(conn, room)
                rows = conn.execute(
                    "SELECT * FROM gallery_items WHERE room = ? ORDER BY id ASC",
                    (clean_room,),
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
        description: str = "",
        room: str = "01",
    ) -> dict[str, Any]:
        if not image_bytes:
            raise ValueError("Uploaded image file is empty.")

        with self.db.transaction() as conn:
            clean_room = self._normalize_and_validate_room(conn, room or "01")

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                img.verify()
            with Image.open(io.BytesIO(image_bytes)) as img:
                fmt = (img.format or "").upper()
                if fmt not in _FORMAT_TO_EXT:
                    raise ValueError(
                        f"Unsupported image format '{fmt or 'unknown'}'. Use PNG, JPG, or WEBP."
                    )
                transposed = ImageOps.exif_transpose(img)
                width, height = transposed.size
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
            raise ValueError("Uploaded file is not a valid image.") from exc

        ext = _FORMAT_TO_EXT[fmt]
        safe_filename = f"art_{uuid.uuid4().hex[:12]}{ext}"
        dest_path = (self.gallery_dir / safe_filename).resolve()
        if self.gallery_dir.resolve() not in dest_path.parents:
            raise ValueError("Invalid target gallery path.")

        clean_title = title.strip()[:64]
        if not clean_title:
            stem = Path(original_filename or "UNTITLED STUDY").stem
            clean_title = (
                " ".join(stem.replace("_", " ").replace("-", " ").split()).upper()[:64]
                or "UNTITLED STUDY"
            )
        clean_year = (year.strip() or str(datetime.now().year))[:8]
        clean_description = (description or "").strip()[:2000]
        now = utc_now_iso()

        dest_path.write_bytes(image_bytes)
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO gallery_items
                        (title, year, description, room, filename, width, height, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_title,
                        clean_year,
                        clean_description,
                        clean_room,
                        safe_filename,
                        int(width),
                        int(height),
                        now,
                    ),
                )
                row = conn.execute(
                    "SELECT * FROM gallery_items WHERE id = ?", (cur.lastrowid,)
                ).fetchone()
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
        description: str | None = None,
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
        if description is not None:
            updates["description"] = description.strip()[:2000]

        with self.db.transaction() as conn:
            if room is not None:
                updates["room"] = self._normalize_and_validate_room(conn, room)

            if not updates:
                row = conn.execute("SELECT * FROM gallery_items WHERE id = ?", (item_id,)).fetchone()
                return self._decorate_item(dict(row)) if row is not None else None

            assignments = ", ".join(f"{col} = ?" for col in updates)
            params = list(updates.values()) + [item_id]
            cur = conn.execute(f"UPDATE gallery_items SET {assignments} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM gallery_items WHERE id = ?", (item_id,)).fetchone()
            return self._decorate_item(dict(row))

    def delete_item(self, item_id: int) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT filename FROM gallery_items WHERE id = ?", (item_id,)
            ).fetchone()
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
                if k == "room_names":
                    continue
                if k in merged:
                    merged[k] = v
        rooms = self.list_rooms()
        merged["room_names"] = {str(r["code"]): str(r["name"]) for r in rooms}
        return merged

    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        current = self.get_settings()

        if "atmosphere" in patch and patch["atmosphere"] is not None:
            val = str(patch["atmosphere"])
            if val not in VALID_ATMOSPHERES:
                raise ValueError(f"Invalid atmosphere '{val}'.")
            current["atmosphere"] = val

        for bool_key in (
            "zen_mode",
            "show_samples",
            "sketch_placard_enabled",
            "raytrace_enabled",
            "lod_enabled",
            "floor_visible",
        ):
            if bool_key in patch and patch[bool_key] is not None:
                current[bool_key] = bool(patch[bool_key])

        if "reflect_strength" in patch and patch["reflect_strength"] is not None:
            current["reflect_strength"] = _clamp_int(
                patch["reflect_strength"], 0, 100, "reflect_strength"
            )

        if "marble_roughness" in patch and patch["marble_roughness"] is not None:
            current["marble_roughness"] = _clamp_int(
                patch["marble_roughness"], 0, 100, "marble_roughness"
            )

        if "marble_style" in patch and patch["marble_style"] is not None:
            val = str(patch["marble_style"]).upper()
            if val not in VALID_MARBLE_STYLES:
                raise ValueError(f"Invalid marble_style '{val}'.")
            current["marble_style"] = val

        if "midline_inches" in patch and patch["midline_inches"] is not None:
            try:
                mid = int(patch["midline_inches"])
            except (TypeError, ValueError) as exc:
                raise ValueError("midline_inches must be 57 or 60.") from exc
            if mid not in VALID_MIDLINE_INCHES:
                raise ValueError(f"Invalid midline_inches '{mid}'. Expected 57 or 60.")
            current["midline_inches"] = mid

        if "fabric_strength" in patch and patch["fabric_strength"] is not None:
            current["fabric_strength"] = _clamp_int(
                patch["fabric_strength"], 0, 150, "fabric_strength"
            )

        if "base_fov" in patch and patch["base_fov"] is not None:
            current["base_fov"] = _clamp_int(patch["base_fov"], 36, 60, "base_fov")

        if "default_mode" in patch and patch["default_mode"] is not None:
            val = str(patch["default_mode"]).upper()
            if val not in VALID_SPATIAL_MODES:
                raise ValueError(f"Invalid default_mode '{val}'.")
            current["default_mode"] = val

        if "room_names" in patch and isinstance(patch["room_names"], dict):
            with self.db.transaction() as conn:
                valid_codes = {
                    str(r["code"])
                    for r in conn.execute("SELECT code FROM gallery_rooms").fetchall()
                }
                for code, label in patch["room_names"].items():
                    clean_code = str(code).strip().upper()
                    if clean_code in valid_codes and isinstance(label, str):
                        cleaned = label.strip()[:64]
                        if cleaned:
                            conn.execute(
                                "UPDATE gallery_rooms SET name = ? WHERE code = ?",
                                (cleaned, clean_code),
                            )
                            current["room_names"][clean_code] = cleaned

        self.db.set_setting(GALLERY_SETTINGS_KEY, current)
        return current

    def reset_settings(self) -> dict[str, Any]:
        defaults = copy.deepcopy(DEFAULT_GALLERY_SETTINGS)
        with self.db.transaction() as conn:
            for code, default_name, _ in DEFAULT_ROOMS:
                conn.execute(
                    "UPDATE gallery_rooms SET name = ? WHERE code = ?",
                    (default_name, code),
                )
            rows = conn.execute(
                "SELECT code, name FROM gallery_rooms ORDER BY sort_order ASC, code ASC"
            ).fetchall()
            defaults["room_names"] = {str(r["code"]): str(r["name"]) for r in rows}
        self.db.set_setting(GALLERY_SETTINGS_KEY, defaults)
        return defaults

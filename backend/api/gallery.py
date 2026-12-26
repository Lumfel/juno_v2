r"""FastAPI router for Juno v2's 3D Art Gallery.

Routes:
- GET    /api/gallery              — list hung artworks + dynamic rooms + Gallery sub-settings
- POST   /api/gallery              — multipart image upload + metadata (stored in gallery/)
- GET    /api/gallery/rooms        — list dynamic 3D rooms
- POST   /api/gallery/rooms        — create a new custom 3D room
- PATCH  /api/gallery/rooms/{code} — rename a custom 3D room
- DELETE /api/gallery/rooms/{code} — delete a 3D room (reassigns its artworks to 'CLOSET')
- PATCH  /api/gallery/settings     — update (or reset) persisted Gallery sub-settings
- PATCH  /api/gallery/{id}         — edit title, year, description, or room of an artwork
- DELETE /api/gallery/{id}         — remove SQLite row + image file from disk
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from backend.api._uploads import MAX_MEDIA_UPLOAD_BYTES, read_upload_limited
from backend.core.gallery import GalleryService


class GalleryRoomCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    code: str | None = Field(default=None, min_length=1, max_length=24)


class GalleryRoomRenameRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)


class GalleryItemUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=64)
    year: str | None = Field(default=None, max_length=8)
    description: str | None = Field(default=None, max_length=2000)
    room: str | None = Field(default=None, min_length=1, max_length=24)


class GallerySettingsUpdateRequest(BaseModel):
    reset: bool = False
    atmosphere: (
        Literal[
            "juno_theme",
            "swiss_white",
            "museum_warm",
            "louvre_stone",
            "dark_gallery",
            "match_theme",
        ]
        | None
    ) = None
    zen_mode: bool | None = None
    show_samples: bool | None = None
    sketch_placard_enabled: bool | None = None
    raytrace_enabled: bool | None = None
    lod_enabled: bool | None = None
    reflect_strength: int | None = Field(default=None, ge=0, le=100)
    marble_roughness: int | None = Field(default=None, ge=0, le=100)
    floor_visible: bool | None = None
    marble_style: Literal["CARRARA", "TRAVERTINE", "NERO"] | None = None
    midline_inches: Literal[57, 60] | None = None
    fabric_strength: int | None = Field(default=None, ge=0, le=150)
    base_fov: int | None = Field(default=None, ge=36, le=60)
    default_mode: (
        Literal[
            "ORBIT",
            "PINCH",
            "SOLID",
            "FAN",
            "WARP",
            "MASP",
            "LOUVRE",
            "ORANGERIE",
            "BARNES",
        ]
        | None
    ) = None
    room_names: dict[str, str] | None = None


def build_gallery_router(gallery: GalleryService) -> APIRouter:
    router = APIRouter(prefix="/api/gallery", tags=["gallery"])

    @router.get("")
    def get_gallery(room: str | None = Query(default=None)) -> dict[str, Any]:
        try:
            items = gallery.list_items(room=room)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "items": items,
            "rooms": gallery.list_rooms(),
            "settings": gallery.get_settings(),
            "gallery_dir": str(gallery.gallery_dir),
        }

    @router.post("", status_code=201)
    async def upload_gallery_item(
        file: UploadFile = File(...),
        title: str = Form(default=""),
        year: str = Form(default=""),
        description: str = Form(default=""),
        room: str = Form(default="01"),
    ) -> dict[str, Any]:
        raw = await read_upload_limited(file, MAX_MEDIA_UPLOAD_BYTES, "Gallery artwork")
        try:
            item = gallery.upload_artwork(
                raw,
                file.filename or "artwork.png",
                title=title,
                year=year,
                description=description,
                room=room,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"item": item}

    # Registered BEFORE `/{id}` so FastAPI resolves `/api/gallery/rooms` & `/settings` cleanly
    @router.get("/rooms")
    def list_gallery_rooms() -> dict[str, Any]:
        return {"rooms": gallery.list_rooms()}

    @router.post("/rooms", status_code=201)
    def create_gallery_room(req: GalleryRoomCreateRequest) -> dict[str, Any]:
        try:
            room = gallery.create_room(req.name, code=req.code)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"room": room, "rooms": gallery.list_rooms()}

    @router.patch("/rooms/{code}")
    def rename_gallery_room(code: str, req: GalleryRoomRenameRequest) -> dict[str, Any]:
        try:
            room = gallery.rename_room(code, req.name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if room is None:
            raise HTTPException(status_code=404, detail=f"Gallery room '{code}' not found.")
        return {"room": room, "rooms": gallery.list_rooms()}

    @router.delete("/rooms/{code}")
    def delete_gallery_room(code: str) -> dict[str, Any]:
        try:
            result = gallery.delete_room(code)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if result is None:
            raise HTTPException(status_code=404, detail=f"Gallery room '{code}' not found.")
        return {**result, "rooms": gallery.list_rooms()}

    @router.patch("/settings")
    def patch_gallery_settings(req: GallerySettingsUpdateRequest) -> dict[str, Any]:
        if req.reset:
            return {"settings": gallery.reset_settings()}
        patch = req.model_dump(exclude_none=True, exclude={"reset"})
        try:
            updated = gallery.update_settings(patch)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"settings": updated}

    @router.patch("/{id}")
    def patch_gallery_item(id: int, req: GalleryItemUpdateRequest) -> dict[str, Any]:
        try:
            updated = gallery.update_item(id, **req.model_dump(exclude_none=True))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Gallery item #{id} not found.")
        return {"item": updated}

    @router.delete("/{id}")
    def delete_gallery_item(id: int) -> dict[str, Any]:
        if not gallery.delete_item(id):
            raise HTTPException(status_code=404, detail=f"Gallery item #{id} not found.")
        return {"deleted": True, "id": id}

    return router

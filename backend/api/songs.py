"""FastAPI endpoints for Versh-Style Songwriting Mode under Juno Word (`/api/songs`)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field

from backend.core.songs import (
    MAX_MEMO_BYTES,
    SongsService,
    export_song_markdown,
    safe_song_filename,
)


class SongCreateRequest(BaseModel):
    title: str = Field(default="Untitled Song", max_length=160)
    artist: str = Field(default="", max_length=120)
    key_sig: str = Field(default="C", max_length=12)
    bpm: int = Field(default=92, ge=30, le=260)
    capo: int = Field(default=0, ge=0, le=12)
    sections: list[dict[str, Any]] | None = None


class SongUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    artist: str | None = Field(default=None, max_length=120)
    key_sig: str | None = Field(default=None, max_length=12)
    bpm: int | None = Field(default=None, ge=30, le=260)
    capo: int | None = Field(default=None, ge=0, le=12)
    sections: list[dict[str, Any]] | None = None


def build_songs_router(songs: SongsService) -> APIRouter:
    router = APIRouter(prefix="/api/songs", tags=["songs"])

    @router.get("/rhymes")
    def get_rhymes(word: str = Query(default="", max_length=80)) -> dict[str, Any]:
        return songs.find_rhymes(word)

    @router.get("")
    def list_songs() -> dict[str, Any]:
        return {"songs": songs.list_songs()}

    @router.post("", status_code=201)
    def create_song(req: SongCreateRequest) -> dict[str, Any]:
        try:
            return {"song": songs.create_song(**req.model_dump())}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/{song_id}")
    def update_song(song_id: int, req: SongUpdateRequest) -> dict[str, Any]:
        try:
            updated = songs.update_song(song_id, **req.model_dump(exclude_none=True))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Song #{song_id} not found.")
        return {"song": updated}

    @router.delete("/{song_id}")
    def delete_song(song_id: int) -> dict[str, Any]:
        if not songs.delete_song(song_id):
            raise HTTPException(status_code=404, detail=f"Song #{song_id} not found.")
        return {"deleted": True, "id": song_id}

    @router.post("/{song_id}/memos", status_code=201)
    async def upload_memo(
        song_id: int,
        audio: UploadFile = File(...),
        section_id: str = Form(default=""),
        label: str = Form(default="Voice Memo"),
        duration_s: float = Form(default=0.0),
    ) -> dict[str, Any]:
        # Chunked streaming read capped strictly at MAX_MEMO_BYTES + 1 (V2-M-03)
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await audio.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_MEMO_BYTES:
                raise HTTPException(status_code=413, detail="Voice memo exceeds 20 MB limit.")
            chunks.append(chunk)
        raw = b"".join(chunks)
        try:
            memo = songs.save_memo(
                song_id,
                section_id=section_id,
                raw_bytes=raw,
                filename=audio.filename or "memo.wav",
                label=label,
                duration_s=duration_s,
            )
            return {"memo": memo}
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/{song_id}/memos/{memo_id}")
    def delete_memo(song_id: int, memo_id: int) -> dict[str, Any]:
        if not songs.delete_memo(song_id, memo_id):
            raise HTTPException(status_code=404, detail=f"Memo #{memo_id} not found.")
        return {"deleted": True, "id": memo_id}

    @router.get("/{song_id}/export")
    def export_song(song_id: int, format: str = Query(default="md")) -> Response:
        song = songs.get_song(song_id)
        if song is None:
            raise HTTPException(status_code=404, detail=f"Song #{song_id} not found.")
        fmt = format.lower().strip()
        if fmt == "json":
            fname = safe_song_filename(song["title"], "json")
            return Response(
                content=json.dumps(song, indent=2, ensure_ascii=False).encode("utf-8"),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{fname}"'},
            )
        fname = safe_song_filename(song["title"], "md")
        md = export_song_markdown(song)
        return Response(
            content=md.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )

    return router

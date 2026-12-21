"""FastAPI endpoints for Phase 9 Juno Piano & Pocket Orchestra."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.core.music_studio import (
    INSTRUMENT_META,
    ORCHESTRA_SECTIONS,
    MusicStudioService,
    generate_musicxml_4,
    parse_juno_sheet,
    render_sheet_to_wav_bytes,
    render_with_musescore_cli,
    rows_to_sheet_code,
    safe_musicxml_filename,
    safe_wav_filename,
    sheet_code_to_rows_with_meta,
    validate_musescore_exe_path,
)

TimeSigSchema = Literal["4/4", "3/4", "6/8"]


class CompositionCreateRequest(BaseModel):
    title: str = Field(default="Untitled Piece", max_length=160)
    sheet_code: str = Field(default="", max_length=65536)
    bpm: int = Field(default=96, ge=30, le=260)
    time_sig: TimeSigSchema = "4/4"
    mixer: dict[str, Any] = Field(default_factory=dict)
    rows: list[dict[str, Any]] = Field(default_factory=list)


class CompositionUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    sheet_code: str | None = Field(default=None, max_length=65536)
    bpm: int | None = Field(default=None, ge=30, le=260)
    time_sig: TimeSigSchema | None = None
    mixer: dict[str, Any] | None = None
    rows: list[dict[str, Any]] | None = None


class SheetParseRequest(BaseModel):
    sheet_code: str = Field(default="", max_length=65536)
    bpm: int = Field(default=96, ge=30, le=260)
    time_sig: TimeSigSchema = "4/4"


class RowsCompileRequest(BaseModel):
    rows: list[dict[str, Any]] = Field(default_factory=list)
    bpm: int = Field(default=96, ge=30, le=260)
    time_sig: TimeSigSchema = "4/4"


class MusicXmlRequest(BaseModel):
    title: str = Field(default="Juno Pocket Orchestra", max_length=160)
    sheet_code: str = Field(default="", max_length=65536)
    bpm: int | None = Field(default=None, ge=30, le=260)
    time_sig: TimeSigSchema = "4/4"
    rows: list[dict[str, Any]] = Field(default_factory=list)
    part_filter: str | None = None


class WavExportRequest(BaseModel):
    title: str = Field(default="Juno Composition", max_length=160)
    sheet_code: str = Field(default="", max_length=65536)
    bpm: int | None = Field(default=None, ge=30, le=260)
    time_sig: TimeSigSchema = "4/4"
    mixer: dict[str, dict[str, Any]] = Field(default_factory=dict)


def build_music_studio_router(studio: MusicStudioService) -> APIRouter:
    router = APIRouter(prefix="/api/piano", tags=["piano"])

    @router.get("/templates")
    def list_templates() -> dict[str, Any]:
        return {
            "templates": studio.get_templates(),
            "sections": ORCHESTRA_SECTIONS,
            "instruments": INSTRUMENT_META,
        }

    @router.post("/parse")
    def parse_sheet(req: SheetParseRequest) -> dict[str, Any]:
        try:
            return parse_juno_sheet(req.sheet_code, default_bpm=req.bpm, default_time_sig=req.time_sig)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/rows-to-sheet")
    def compile_rows(req: RowsCompileRequest) -> dict[str, Any]:
        sheet = rows_to_sheet_code(req.rows, bpm=req.bpm, time_sig=req.time_sig)
        parsed = parse_juno_sheet(sheet, default_bpm=req.bpm, default_time_sig=req.time_sig)
        return {"sheet_code": sheet, "parsed": parsed}

    @router.post("/sheet-to-rows")
    def extract_rows(req: SheetParseRequest) -> dict[str, Any]:
        try:
            return sheet_code_to_rows_with_meta(req.sheet_code, bpm=req.bpm, time_sig=req.time_sig)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/musicxml")
    def build_musicxml(req: MusicXmlRequest) -> dict[str, Any]:
        try:
            return generate_musicxml_4(
                req.sheet_code,
                title=req.title,
                bpm=req.bpm,
                time_sig=req.time_sig,
                rows=req.rows or None,
                part_filter=req.part_filter,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/export-musicxml")
    def export_musicxml(req: MusicXmlRequest) -> Response:
        try:
            res = generate_musicxml_4(
                req.sheet_code,
                title=req.title,
                bpm=req.bpm,
                time_sig=req.time_sig,
                rows=req.rows or None,
                part_filter=req.part_filter,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        fname = safe_musicxml_filename(req.title)
        return Response(
            content=res["musicxml"].encode("utf-8"),
            media_type="application/vnd.recordare.musicxml+xml",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )

    @router.post("/musescore-render")
    def musescore_render(req: MusicXmlRequest, request: Request) -> dict[str, Any]:
        client_host = (request.client.host if request.client else "").strip().lower()
        if client_host not in ("127.0.0.1", "::1", "localhost", "testclient"):
            raise HTTPException(status_code=403, detail="Local MuseScore rendering is restricted to loopback clients.")
        exe = str(studio.db.get_setting("musescore_exe_path", "") or "").strip()
        if not exe:
            raise HTTPException(
                status_code=400,
                detail="Optional MuseScore4.exe path is not configured in Settings. Using built-in offline SVG engraving.",
            )
        try:
            validated_exe = validate_musescore_exe_path(exe)
            xml_res = generate_musicxml_4(
                req.sheet_code,
                title=req.title,
                bpm=req.bpm,
                time_sig=req.time_sig,
                rows=req.rows or None,
                part_filter=req.part_filter,
            )
            return render_with_musescore_cli(xml_res["musicxml"], musescore_exe=validated_exe, output_format="svg")
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/compositions")
    def list_compositions() -> dict[str, Any]:
        return {"compositions": studio.list_compositions()}

    @router.post("/compositions", status_code=201)
    def create_composition(req: CompositionCreateRequest) -> dict[str, Any]:
        comp = studio.create_composition(**req.model_dump())
        return {"composition": comp}

    @router.patch("/compositions/{id}")
    def update_composition(id: int, req: CompositionUpdateRequest) -> dict[str, Any]:
        updated = studio.update_composition(id, **req.model_dump(exclude_none=True))
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Composition #{id} not found.")
        return {"composition": updated}

    @router.delete("/compositions/{id}")
    def delete_composition(id: int) -> dict[str, Any]:
        if not studio.delete_composition(id):
            raise HTTPException(status_code=404, detail=f"Composition #{id} not found.")
        return {"deleted": True, "id": id}

    @router.post("/export-wav")
    def export_wav(req: WavExportRequest) -> Response:
        try:
            wav_bytes, _parsed = render_sheet_to_wav_bytes(
                req.sheet_code,
                bpm=req.bpm,
                time_sig=req.time_sig,
                mixer=req.mixer,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        fname = safe_wav_filename(req.title)
        return Response(
            content=wav_bytes,
            media_type="audio/wav",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )

    @router.post("/save-to-music", status_code=201)
    def save_to_music(req: WavExportRequest) -> dict[str, Any]:
        try:
            return studio.save_wav_to_music_folder(
                title=req.title,
                sheet_code=req.sheet_code,
                bpm=req.bpm,
                time_sig=req.time_sig,
                mixer=req.mixer,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router

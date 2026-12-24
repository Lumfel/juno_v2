r"""FastAPI endpoints for Juno Word Pro (`documents`, templates, versions, media, `.docx`/`.md`/`.html` I/O)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field

from backend.core.documents import DocumentsService, MAX_IMPORT_BYTES, MAX_MEDIA_BYTES

_UPLOAD_CHUNK_BYTES = 64 * 1024  # 64 KB streaming chunks


async def _read_upload_limited(upload: UploadFile, max_bytes: int, label: str) -> bytes:
    """Read an uploaded file in 64 KB chunks and abort immediately with 413 on overflow."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            mb = max(1, max_bytes // (1024 * 1024))
            raise HTTPException(
                status_code=413,
                detail=f"{label} exceeds maximum size limit ({mb} MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)

PageSizeSchema = Literal["a4", "letter", "legal", "a5", "b5"]
MarginsSchema = Literal["normal", "narrow", "wide", "custom"]
OrientationSchema = Literal["portrait", "landscape"]
PaperStyleSchema = Literal["print_white", "sepia", "dark"]
LineSpacingSchema = Literal["1.15", "1.5", "2.0"]


class DocumentCreateRequest(BaseModel):
    title: str = Field(default="Untitled Document", max_length=200)
    content_html: str = ""
    plain_text: str | None = None
    dialect: Literal["en-US", "en-GB"] = "en-US"
    ignored_rules: list[str] = Field(default_factory=list)
    page_size: PageSizeSchema = "a4"
    margins: MarginsSchema = "normal"
    orientation: OrientationSchema = "portrait"
    paper_style: PaperStyleSchema = "print_white"
    header_text: str = ""
    footer_text: str = ""
    line_spacing: LineSpacingSchema = "1.5"
    comments: list[dict[str, Any]] = Field(default_factory=list)
    word_goal: int = Field(default=0, ge=0)
    custom_margins: dict[str, Any] | None = None
    indents: dict[str, Any] | None = None
    storyboard: dict[str, Any] | None = None
    header_footer: dict[str, Any] | None = None
    sections: list[dict[str, Any]] | None = None
    styles: dict[str, Any] | None = None


class DocumentUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    content_html: str | None = None
    plain_text: str | None = None
    dialect: Literal["en-US", "en-GB"] | None = None
    ignored_rules: list[str] | None = None
    page_size: PageSizeSchema | None = None
    margins: MarginsSchema | None = None
    orientation: OrientationSchema | None = None
    paper_style: PaperStyleSchema | None = None
    header_text: str | None = None
    footer_text: str | None = None
    line_spacing: LineSpacingSchema | None = None
    comments: list[dict[str, Any]] | None = None
    word_goal: int | None = Field(default=None, ge=0)
    custom_margins: dict[str, Any] | None = None
    indents: dict[str, Any] | None = None
    storyboard: dict[str, Any] | None = None
    header_footer: dict[str, Any] | None = None
    sections: list[dict[str, Any]] | None = None
    styles: dict[str, Any] | None = None


class QuickFlashcardRequest(BaseModel):
    front: str = Field(..., min_length=1, max_length=500)
    back: str = Field(..., min_length=1, max_length=2000)
    tags: str = Field(default="", max_length=200)
    deck_name: str = Field(default="Word & Dictionary", max_length=120)


class VersionCreateRequest(BaseModel):
    label: str = Field(default="Checkpoint", max_length=120)


class MailMergeRequest(BaseModel):
    rows: list[dict[str, Any]] = Field(..., min_length=1, max_length=200)
    output_format: Literal["docx_zip", "html_pack"] = "docx_zip"
    filename_column: str = Field(default="", max_length=80)
    track_mode: Literal["accept", "reject", "markup"] = "accept"


class StoryboardUpdateRequest(BaseModel):
    scenes: list[dict[str, Any]] | None = None
    nodes: list[dict[str, Any]] | None = None
    edges: list[dict[str, Any]] = Field(default_factory=list)
    viewport: dict[str, Any] | None = None


def build_documents_router(docs: DocumentsService) -> APIRouter:
    router = APIRouter(prefix="/api/documents", tags=["documents"])

    @router.get("/templates")
    def list_templates() -> dict[str, Any]:
        return {"templates": docs.get_templates()}

    @router.post("/media", status_code=201)
    async def upload_media(file: UploadFile = File(...)) -> dict[str, Any]:
        raw = await _read_upload_limited(file, MAX_MEDIA_BYTES, "Uploaded media")
        try:
            saved = docs.save_media_bytes(raw, file.filename or "image.png")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"media": saved}

    @router.post("/send-to-flashcards", status_code=201)
    def send_to_flashcards(req: QuickFlashcardRequest) -> dict[str, Any]:
        try:
            return docs.send_to_flashcards(
                front=req.front,
                back=req.back,
                tags=req.tags,
                deck_name=req.deck_name,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("")
    def list_documents() -> dict[str, Any]:
        return {"documents": docs.list_documents()}

    @router.post("", status_code=201)
    def create_document(req: DocumentCreateRequest) -> dict[str, Any]:
        doc = docs.create_document(**req.model_dump())
        return {"document": doc}

    @router.post("/import", status_code=201)
    async def import_document_file(
        file: UploadFile = File(...),
        dialect: Literal["en-US", "en-GB"] = Form(default="en-US"),
    ) -> dict[str, Any]:
        raw = await _read_upload_limited(file, MAX_IMPORT_BYTES, "Imported document")
        try:
            doc = docs.import_file_bytes(
                raw,
                filename=file.filename or "Imported.docx",
                dialect=dialect,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"document": doc}

    @router.get("/{id}")
    def get_document(id: int) -> dict[str, Any]:
        doc = docs.get_document(id)
        if doc is None:
            raise HTTPException(status_code=404, detail=f"Document #{id} not found.")
        return {"document": doc}

    @router.patch("/{id}")
    def update_document(id: int, req: DocumentUpdateRequest) -> dict[str, Any]:
        updated = docs.update_document(id, **req.model_dump(exclude_none=True))
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Document #{id} not found.")
        return {"document": updated}

    @router.delete("/{id}")
    def delete_document(id: int) -> dict[str, Any]:
        if not docs.delete_document(id):
            raise HTTPException(status_code=404, detail=f"Document #{id} not found.")
        return {"deleted": True, "id": id}

    @router.get("/{id}/storyboard")
    def get_storyboard(id: int) -> dict[str, Any]:
        sb = docs.get_storyboard(id)
        if sb is None:
            raise HTTPException(status_code=404, detail=f"Document #{id} not found.")
        return {"document_id": id, "storyboard": sb}

    @router.patch("/{id}/storyboard")
    def update_storyboard(id: int, req: StoryboardUpdateRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "scenes": req.scenes if req.scenes is not None else (req.nodes or []),
            "edges": req.edges,
            "viewport": req.viewport or {},
        }
        updated = docs.update_storyboard(id, payload)
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Document #{id} not found.")
        return {"document_id": id, "storyboard": updated}

    @router.get("/{id}/versions")
    def list_versions(id: int) -> dict[str, Any]:
        return {"versions": docs.list_versions(id)}

    @router.post("/{id}/versions", status_code=201)
    def create_version(id: int, req: VersionCreateRequest) -> dict[str, Any]:
        try:
            ver = docs.create_version(id, label=req.label)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"version": ver}

    @router.post("/{id}/versions/{vid}/restore")
    def restore_version(id: int, vid: int) -> dict[str, Any]:
        try:
            restored = docs.restore_version(id, vid)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"document": restored}

    @router.get("/{id}/export")
    def export_document(
        id: int,
        format: Literal["docx", "md", "html"] = Query(default="docx"),
        track_mode: Literal["accept", "reject", "markup"] = Query(default="accept"),
    ) -> Response:
        try:
            if format == "md":
                data, filename = docs.export_markdown_bytes(id, track_mode=track_mode)
                mime = "text/markdown; charset=utf-8"
            elif format == "html":
                data, filename = docs.export_html_bytes(id, track_mode=track_mode)
                mime = "text/html; charset=utf-8"
            else:
                data, filename = docs.export_docx_bytes(id, track_mode=track_mode)
                mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Response(
            content=data,
            media_type=mime,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @router.post("/{id}/mail-merge")
    def mail_merge_document(id: int, req: MailMergeRequest) -> Response:
        try:
            data, filename, mime = docs.export_mail_merge_bytes(
                id,
                req.rows,
                output_format=req.output_format,
                filename_column=req.filename_column,
                track_mode=req.track_mode,
            )
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(
            content=data,
            media_type=mime,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return router

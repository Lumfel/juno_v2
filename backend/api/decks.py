r"""FastAPI endpoints for Juno Slides Pro (`decks`, themes, freeform elements, `.pptx` export & import)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from backend.api._uploads import MAX_DEFAULT_UPLOAD_BYTES, read_upload_limited
from backend.core.decks import DecksService

SlideLayoutSchema = Literal[
    "title",
    "title_body",
    "two_column",
    "image_right",
    "image_full",
    "quote",
    "blank",
    "kpi_metrics",
]
DeckThemeSchema = Literal[
    "match_juno",
    "juno_night",
    "swiss_white",
    "editorial_warm",
    "emerald_exec",
    "monochrome_noir",
    "gradient_prism",
]
TransitionSchema = Literal["none", "fade", "slide", "wipe", "zoom", "morph"]


class SlideBackgroundPayload(BaseModel):
    color: str = ""
    gradient: str = ""
    image_filename: str = ""


class SlidePayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = ""
    layout: SlideLayoutSchema = "title_body"
    heading: str = ""
    subheading: str = ""
    body: str = ""
    body_right: str = ""
    image_filename: str = ""
    notes: str = ""
    background: SlideBackgroundPayload | None = None
    transition: TransitionSchema = "fade"
    transition_ms: int = 420
    hidden: bool = False
    show_slide_number: bool = False
    footer_text: str = ""
    elements: list[dict[str, Any]] | None = None


class DeckCreateRequest(BaseModel):
    title: str = Field(default="Untitled Deck", max_length=200)
    dialect: Literal["en-US", "en-GB"] = "en-US"
    theme_preset: DeckThemeSchema = "juno_night"
    slides: list[SlidePayload] | None = None
    deck_meta: dict[str, Any] | None = None


class DeckUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    dialect: Literal["en-US", "en-GB"] | None = None
    theme_preset: DeckThemeSchema | None = None
    slides: list[SlidePayload] | None = None
    deck_meta: dict[str, Any] | None = None


def build_decks_router(decks: DecksService) -> APIRouter:
    router = APIRouter(prefix="/api/decks", tags=["decks"])

    @router.get("/themes")
    def list_themes() -> dict[str, Any]:
        return {"themes": decks.get_themes()}

    @router.get("")
    def list_decks() -> dict[str, Any]:
        return {"decks": decks.list_decks()}

    @router.post("", status_code=201)
    def create_deck(req: DeckCreateRequest) -> dict[str, Any]:
        deck = decks.create_deck(
            title=req.title,
            dialect=req.dialect,
            theme_preset=req.theme_preset,
            slides=[s.model_dump(exclude_none=True) for s in req.slides] if req.slides is not None else None,
            deck_meta=req.deck_meta,
        )
        return {"deck": deck}

    @router.post("/import", status_code=201)
    async def import_pptx(
        file: UploadFile = File(...),
        dialect: Literal["en-US", "en-GB"] = Form(default="en-US"),
    ) -> dict[str, Any]:
        raw = await read_upload_limited(file, MAX_DEFAULT_UPLOAD_BYTES, "Imported presentation")
        try:
            deck = decks.import_pptx_bytes(
                raw,
                filename=file.filename or "Imported.pptx",
                dialect=dialect,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"deck": deck}

    @router.get("/{id}")
    def get_deck(id: int) -> dict[str, Any]:
        deck = decks.get_deck(id)
        if deck is None:
            raise HTTPException(status_code=404, detail=f"Deck #{id} not found.")
        return {"deck": deck}

    @router.patch("/{id}")
    def update_deck(id: int, req: DeckUpdateRequest) -> dict[str, Any]:
        updated = decks.update_deck(
            id,
            title=req.title,
            dialect=req.dialect,
            theme_preset=req.theme_preset,
            slides=[s.model_dump(exclude_none=True) for s in req.slides] if req.slides is not None else None,
            deck_meta=req.deck_meta,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Deck #{id} not found.")
        return {"deck": updated}

    @router.delete("/{id}")
    def delete_deck(id: int) -> dict[str, Any]:
        if not decks.delete_deck(id):
            raise HTTPException(status_code=404, detail=f"Deck #{id} not found.")
        return {"deleted": True, "id": id}

    @router.get("/{id}/export")
    def export_pptx(id: int) -> Response:
        try:
            data, filename = decks.export_pptx_bytes(id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return router

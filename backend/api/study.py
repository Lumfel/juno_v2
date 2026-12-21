"""FastAPI endpoints for Phase 8 Juno Study & Flashcards (100% offline SM-2)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.core.study import ReviewRating, StudyService


class DeckCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)


class DeckUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)


class CardCreateRequest(BaseModel):
    deck_id: int
    front: str = Field(default="", max_length=1000)
    back: str = Field(default="", max_length=2500)
    cloze_text: str = Field(default="", max_length=2500)
    tags: str = Field(default="", max_length=250)
    image_filename: str = Field(default="", max_length=200)


class CardUpdateRequest(BaseModel):
    deck_id: int | None = None
    front: str | None = Field(default=None, max_length=1000)
    back: str | None = Field(default=None, max_length=2500)
    cloze_text: str | None = Field(default=None, max_length=2500)
    tags: str | None = Field(default=None, max_length=250)
    image_filename: str | None = Field(default=None, max_length=200)


class ReviewSubmitRequest(BaseModel):
    rating: Literal["again", "hard", "good", "easy"]


class QuickAddCardRequest(BaseModel):
    front: str = Field(..., min_length=1, max_length=1000)
    back: str = Field(..., min_length=1, max_length=2500)
    cloze_text: str = Field(default="", max_length=2500)
    tags: str = Field(default="", max_length=250)
    deck_name: str = Field(default="Word & Dictionary", max_length=120)


def build_study_router(study: StudyService) -> APIRouter:
    router = APIRouter(prefix="/api/study", tags=["study"])

    @router.get("/stats")
    def study_stats() -> dict[str, Any]:
        return study.get_stats()

    @router.get("/decks")
    def list_study_decks(seed_if_empty: bool = Query(default=False)) -> dict[str, Any]:
        if seed_if_empty:
            study.ensure_starter_deck()
        return {"decks": study.list_decks(), "stats": study.get_stats()}

    @router.post("/decks", status_code=201)
    def create_study_deck(req: DeckCreateRequest) -> dict[str, Any]:
        try:
            deck = study.create_deck(req.name, req.description)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"deck": deck}

    @router.patch("/decks/{id}")
    def update_study_deck(id: int, req: DeckUpdateRequest) -> dict[str, Any]:
        updated = study.update_deck(id, **req.model_dump(exclude_none=True))
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Study deck #{id} not found.")
        return {"deck": updated}

    @router.delete("/decks/{id}")
    def delete_study_deck(id: int) -> dict[str, Any]:
        if not study.delete_deck(id):
            raise HTTPException(status_code=404, detail=f"Study deck #{id} not found.")
        return {"deleted": True, "id": id}

    @router.get("/cards")
    def list_study_cards(
        deck_id: int | None = Query(default=None),
        due_only: bool = Query(default=False),
        tag: str = Query(default=""),
        q: str = Query(default=""),
    ) -> dict[str, Any]:
        return {"cards": study.list_cards(deck_id=deck_id, due_only=due_only, tag=tag, q=q)}

    @router.post("/cards", status_code=201)
    def create_study_card(req: CardCreateRequest) -> dict[str, Any]:
        try:
            card = study.create_card(**req.model_dump())
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"card": card}

    @router.patch("/cards/{id}")
    def update_study_card(id: int, req: CardUpdateRequest) -> dict[str, Any]:
        updated = study.update_card(id, **req.model_dump(exclude_none=True))
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Study card #{id} not found.")
        return {"card": updated}

    @router.delete("/cards/{id}")
    def delete_study_card(id: int) -> dict[str, Any]:
        if not study.delete_card(id):
            raise HTTPException(status_code=404, detail=f"Study card #{id} not found.")
        return {"deleted": True, "id": id}

    @router.post("/cards/{id}/review")
    def submit_card_review(id: int, req: ReviewSubmitRequest) -> dict[str, Any]:
        try:
            res = study.review_card(id, rating=req.rating)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {**res, "stats": study.get_stats()}

    @router.post("/quick-add", status_code=201)
    def quick_add_flashcard(req: QuickAddCardRequest) -> dict[str, Any]:
        try:
            return study.quick_add_card(**req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router

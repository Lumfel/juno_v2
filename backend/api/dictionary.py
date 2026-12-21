"""FastAPI router for Phase 5 Full Offline Dictionary & Generational Slang (`data/dictionary.db`)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from backend.core import OfflineDictionary

DictLangSchema = Literal["en", "hil", "tl", "es"]


class OfflineDictionaryEntryCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    word: str = Field(..., min_length=1, max_length=120)
    definition: str = Field(..., min_length=1, max_length=1000)
    lang: DictLangSchema = "en"
    dialect: str = ""
    pos: str = "noun"
    synonyms: list[str] = Field(default_factory=list)
    antonyms: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    cross_links: dict[str, str] = Field(default_factory=dict)
    era: str = ""
    era_years: str = ""
    writing_register: str = Field(default="standard", alias="register")
    plain_meaning: str = ""


def build_dictionary_router(dictionary: OfflineDictionary) -> APIRouter:
    router = APIRouter(prefix="/api/dictionary", tags=["dictionary"])

    @router.get("/stats")
    def dictionary_stats() -> dict[str, Any]:
        return dictionary.stats()

    @router.get("/search")
    def search_dictionary(
        q: str = Query(default=""),
        lang: str = Query(default="all"),
        era: str = Query(default="all"),
        slang_only: bool = Query(default=False),
        limit: int = Query(default=40, ge=1, le=120),
    ) -> dict[str, Any]:
        return dictionary.search(
            q,
            lang=lang,
            era=era,
            slang_only=slang_only,
            limit=limit,
        )

    @router.get("/lookup/{word}")
    def lookup_word(
        word: str,
        lang: str = Query(default="all"),
    ) -> dict[str, Any]:
        return dictionary.lookup(word, lang=lang)

    @router.post("/entries", status_code=201)
    def add_dictionary_entry(req: OfflineDictionaryEntryCreate) -> dict[str, Any]:
        try:
            entry = dictionary.add_entry(
                word=req.word,
                definition=req.definition,
                lang=req.lang,
                dialect=req.dialect,
                pos=req.pos,
                synonyms=req.synonyms,
                antonyms=req.antonyms,
                examples=req.examples,
                cross_links=req.cross_links,
                era=req.era,
                era_years=req.era_years,
                register=req.writing_register,
                plain_meaning=req.plain_meaning,
                source="user",
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"entry": entry, "stats": dictionary.stats()}

    @router.post("/import")
    async def import_dictionary_pack(file: UploadFile = File(...)) -> dict[str, Any]:
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="Uploaded dictionary pack is empty.")
        try:
            return dictionary.import_pack(raw, filename=file.filename or "pack.csv")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router

"""FastAPI router for the Offline Multilingual Dictionary (`data/dictionary.db`)."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from backend.core import OfflineDictionary
from backend.core.dictionary import detect_pack_format

DictLangSchema = Literal["en", "hil", "tl", "es"]
MAX_UPLOAD_PACK_BYTES = 512 * 1024 * 1024  # 512 MB streaming cap for large Kaikki/WordNet packs
_UPLOAD_CHUNK_BYTES = 1024 * 1024  # 1 MB streaming chunks (low RAM)


class OfflineDictionaryEntryCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    word: str = Field(..., min_length=1, max_length=120)
    definitions: list[str] = Field(default_factory=list)
    definition: str = Field(default="", max_length=1000)
    lang: DictLangSchema = "en"
    phonetic: str = Field(default="", max_length=120)
    part_of_speech: str = Field(default="noun", alias="pos", max_length=40)
    synonyms: list[str] = Field(default_factory=list)
    antonyms: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    cross_links: dict[str, str] = Field(default_factory=dict)


def build_dictionary_router(dictionary: OfflineDictionary) -> APIRouter:
    router = APIRouter(prefix="/api/dictionary", tags=["dictionary"])

    @router.get("/stats")
    def dictionary_stats() -> dict[str, Any]:
        return dictionary.stats()

    @router.get("/search")
    def search_dictionary(
        q: str = Query(default=""),
        lang: str = Query(default="all"),
        limit: int = Query(default=40, ge=1, le=120),
    ) -> dict[str, Any]:
        return dictionary.search(q, lang=lang, limit=limit)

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
                definitions=req.definitions,
                definition=req.definition,
                lang=req.lang,
                phonetic=req.phonetic,
                part_of_speech=req.part_of_speech,
                synonyms=req.synonyms,
                antonyms=req.antonyms,
                examples=req.examples,
                cross_links=req.cross_links,
                source="user",
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"entry": entry, "stats": dictionary.stats()}

    @router.post("/import")
    async def import_dictionary_pack(
        file: UploadFile = File(...),
        lang: str | None = Query(default=None),
    ) -> dict[str, Any]:
        orig_name = Path(file.filename or "pack.csv").name
        try:
            detect_pack_format(orig_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        safe_suffix = re.sub(r"[^A-Za-z0-9._-]", "_", orig_name)[-24:] or "pack.csv"
        tmp_path: str | None = None
        total_bytes = 0
        try:
            with tempfile.NamedTemporaryFile(
                prefix="juno_dict_pack_",
                suffix="_" + safe_suffix,
                delete=False,
            ) as tmp_fh:
                tmp_path = tmp_fh.name
                while True:
                    chunk = await file.read(_UPLOAD_CHUNK_BYTES)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > MAX_UPLOAD_PACK_BYTES:
                        raise HTTPException(
                            status_code=413,
                            detail="Dictionary pack exceeds 512 MB web upload limit. Use scripts/import_dictionary_pack.py for larger dumps.",
                        )
                    tmp_fh.write(chunk)

            if total_bytes == 0:
                raise HTTPException(status_code=400, detail="Uploaded dictionary pack is empty.")

            return dictionary.import_pack_file(
                tmp_path,
                original_filename=orig_name,
                default_lang=lang,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        finally:
            await file.close()
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    return router

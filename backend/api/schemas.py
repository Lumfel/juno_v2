"""Pydantic v2 request/response schemas for Juno v2 FastAPI endpoints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class SettingUpdateRequest(BaseModel):
    value: Any


class BulkSettingsRequest(BaseModel):
    settings: dict[str, Any]


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    color: str = "#0b72a8"


class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)
    start_date: str | None = None
    days: int = Field(default=1, ge=1)
    notes: str = ""
    priority: str = "normal"
    color: str = ""
    workspace_id: int = 1


class TaskUpdateRequest(BaseModel):
    title: str | None = None
    start_date: str | None = None
    days: int | None = Field(default=None, ge=1)
    notes: str | None = None
    done: bool | None = None
    priority: str | None = None
    color: str | None = None
    workspace_id: int | None = None


class ReminderCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)
    due_at: str = Field(..., min_length=1)
    workspace_id: int = 1


class ReminderUpdateRequest(BaseModel):
    title: str | None = None
    due_at: str | None = None
    done: bool | None = None
    notified: bool | None = None
    workspace_id: int | None = None


class WorkflowNodeCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    kind: str = "task"
    x: float = 120.0
    y: float = 120.0
    notes: str = ""
    color: str = ""
    workspace_id: int = 1


class WorkflowNodeUpdateRequest(BaseModel):
    title: str | None = None
    kind: str | None = None
    x: float | None = None
    y: float | None = None
    notes: str | None = None
    color: str | None = None


class WorkflowEdgeCreateRequest(BaseModel):
    source_id: int
    target_id: int
    label: str = ""
    workspace_id: int = 1


class LedgerEntryCreateRequest(BaseModel):
    kind: Literal["income", "expense", "transfer"] = "expense"
    amount_cents: int = Field(..., gt=0)
    description: str = Field(..., min_length=1, max_length=240)
    category: str = ""
    account: str = ""
    counter_account: str = ""
    entry_date: str | None = None
    currency: str | None = None
    workspace_id: int = 1
    template_key: str = ""
    payee: str = ""
    tags: str = ""


class LedgerReverseRequest(BaseModel):
    reason: str = ""


class MemoryNoteCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    content: str = Field(..., min_length=1)
    tags: str = ""
    pinned: bool = False


class MemoryNoteUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    content: str | None = Field(default=None, min_length=1)
    tags: str | None = None
    pinned: bool | None = None


LangCodeSchema = Literal["en", "tl", "hil", "fr", "es", "ja"]
DialectSchema = Literal["en-US", "en-GB"]
RegisterSchema = Literal["formal", "casual"]


class TranslateRequest(BaseModel):
    text: str = Field(..., max_length=50_000)
    source_lang: LangCodeSchema
    target_lang: LangCodeSchema


class LexiconAddRequest(BaseModel):
    en: str = Field(..., min_length=1)
    tl: str = ""
    hil: str = ""
    fr: str = ""
    es: str = ""
    ja: str = ""
    ja_romaji: str = ""
    pos: str = "noun"
    gender: str = ""
    notes: str = ""


class GrammarCheckRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    text: str = Field(..., max_length=200_000)
    dialect: DialectSchema = "en-US"
    writing_register: RegisterSchema = Field(default="formal", alias="register")


class DialectConvertRequest(BaseModel):
    text: str = Field(..., max_length=200_000)
    target_dialect: DialectSchema


class DictionaryAddRequest(BaseModel):
    word: str = Field(..., min_length=1, max_length=120)
    notes: str = ""


class ChatStreamRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: str = "default"
    mode: Literal["friend", "editor", "workspace", "translate_polish"] = "friend"
    model: str | None = None

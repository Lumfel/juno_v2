"""FastAPI REST & SSE route definitions shared identically by Desktop and Web modes.

Uses standard FastAPI `{id}` path parameters, Pydantic v2 models, SQLite WAL/FTS5,
reversible Ledger + 1-click Undo snapshots, 6-stage non-AI RBMT Translator,
and SSE chat streaming with Modelfile purity in Pure Chat.
"""

from __future__ import annotations

import asyncio
import hmac
import json
import re
from contextlib import aclosing
from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Literal
from urllib.parse import quote, urlparse

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.api._uploads import MAX_DEFAULT_UPLOAD_BYTES, read_upload_limited
from backend.core import (
    OLLAMA_BASE_URL,
    VALID_THEMES,
    GrammarEngine,
    JunoDatabase,
    LedgerService,
    LocalVoiceTranscriber,
    OfflineDictionary,
    OfflineTTSEngine,
    OfflineTranslator,
    OllamaClient,
    ReminderTicker,
    UndoManager,
    classify_intent,
    get_app_info,
    list_system_fonts,
    strip_think_blocks,
    validate_musescore_exe_path,
)

from .schemas import (
    BulkSettingsRequest,
    ChatStreamRequest,
    DialectConvertRequest,
    DictionaryAddRequest,
    GrammarCheckRequest,
    LedgerEntryCreateRequest,
    LedgerReverseRequest,
    LexiconAddRequest,
    MemoryNoteCreateRequest,
    MemoryNoteUpdateRequest,
    ReminderCreateRequest,
    ReminderUpdateRequest,
    SettingUpdateRequest,
    TaskCreateRequest,
    TaskUpdateRequest,
    TranslateRequest,
    WorkflowEdgeCreateRequest,
    WorkflowNodeCreateRequest,
    WorkflowNodeUpdateRequest,
    WorkspaceCreateRequest,
)

AUDIO_EXTENSIONS = {".mp3", ".ogg", ".oga", ".opus", ".wav", ".m4a", ".aac", ".flac", ".webm"}
_AUDIO_EXT_RE = re.compile(r"\.(mp3|ogg|oga|opus|wav|m4a|aac|flac|webm)$", re.IGNORECASE)


def _format_track_name(filename: str) -> str:
    return re.sub(r"_+", " ", _AUDIO_EXT_RE.sub("", filename)).strip()


@dataclass
class AppServices:
    mode: str
    db: JunoDatabase
    undo: UndoManager
    ledger: LedgerService
    translator: OfflineTranslator
    grammar: GrammarEngine
    ollama: OllamaClient
    music_dir: Path
    voice: LocalVoiceTranscriber
    ticker: ReminderTicker
    dictionary: OfflineDictionary | None = None
    tts: OfflineTTSEngine | None = None
    on_shutdown_request: Callable[[], None] | None = None
    shutdown_token: str = ""


class TranslateModeRequest(TranslateRequest):
    mode: Literal["matrix", "deep"] = "matrix"


class VoiceTTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=12000)
    voice: str | None = Field(default=None, max_length=260)
    rate: float = Field(default=1.0, ge=0.6, le=1.6)


_VALID_CROSS_APP_HOTKEYS = frozenset({
    "ctrl+alt+space",
    "ctrl+shift+space",
    "alt+shift+space",
    "ctrl+alt+j",
    "ctrl+shift+d",
})


_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})


def _is_loopback_request(request: Request) -> bool:
    client_host = (request.client.host if request.client else "").strip().lower()
    return client_host in _LOOPBACK_HOSTS


def _sse_event(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def build_api_router(services: AppServices) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["juno"])

    # ------------------------------------------------------------------
    # Health & Ollama status
    # ------------------------------------------------------------------
    @router.get("/health")
    def health() -> dict[str, Any]:
        payload = get_app_info().to_dict()
        payload["mode"] = services.mode
        payload["db_pragmas"] = services.db.get_pragmas()
        payload["ollama_url"] = services.ollama.base_url
        return payload

    @router.get("/system/fonts")
    def system_fonts() -> dict[str, Any]:
        """Read-only offline enumeration of OS-installed font family names."""
        return list_system_fonts()

    @router.get("/system/session")
    def system_session(request: Request) -> dict[str, Any]:
        """Issue the per-launch shutdown token exclusively to loopback same-origin app sessions (V2-H-01)."""
        if not _is_loopback_request(request):
            raise HTTPException(status_code=403, detail="System session token is restricted to localhost.")
        sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
        if sec_fetch_site == "cross-site":
            raise HTTPException(status_code=403, detail="Cross-site token requests are blocked.")
        origin = (request.headers.get("origin") or "").strip()
        if origin:
            p_org = urlparse(origin)
            host_hdr = (request.headers.get("host") or "").strip()
            p_req = urlparse(f"{request.url.scheme or 'http'}://{host_hdr}") if host_hdr else None
            if p_req is None or (p_org.hostname or "").lower() != (p_req.hostname or "").lower() or (p_org.port or (443 if p_org.scheme == "https" else 80)) != (p_req.port or (443 if p_req.scheme == "https" else 80)):
                raise HTTPException(status_code=403, detail="Cross-origin token requests are blocked.")
        return {"shutdown_token": services.shutdown_token, "mode": services.mode}

    @router.post("/system/shutdown")
    async def system_shutdown(request: Request) -> dict[str, Any]:
        """Localhost-only clean teardown requiring per-launch X-Juno-Shutdown-Token (V2-H-01)."""
        if not _is_loopback_request(request):
            raise HTTPException(status_code=403, detail="Shutdown is restricted to localhost.")

        provided = (request.headers.get("x-juno-shutdown-token") or "").strip()
        if not services.shutdown_token or not provided or not hmac.compare_digest(provided, services.shutdown_token):
            raise HTTPException(status_code=403, detail="Missing or invalid X-Juno-Shutdown-Token.")

        await services.ticker.stop()
        services.voice.unload()
        if services.tts is not None:
            services.tts.unload()
        db_cp = services.db.checkpoint_and_release()
        dict_cp = services.dictionary.checkpoint_and_release() if services.dictionary is not None else None

        if services.on_shutdown_request is not None:
            loop = asyncio.get_running_loop()
            loop.call_later(0.15, services.on_shutdown_request)

        return {
            "ok": True,
            "mode": services.mode,
            "checkpoint": {"juno_db": db_cp, "dictionary_db": dict_cp},
            "message": "Juno has stopped — you may now safely eject your external drive.",
        }

    @router.get("/ollama/models")
    async def ollama_models() -> dict[str, Any]:
        try:
            models = await services.ollama.list_models()
            return {"online": True, "models": models, "base_url": services.ollama.base_url}
        except Exception as exc:
            return {
                "online": False,
                "models": [],
                "base_url": services.ollama.base_url,
                "error": str(exc),
            }

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    @router.get("/settings")
    def list_settings() -> dict[str, Any]:
        return {
            "settings": services.db.get_all_settings(),
            "valid_themes": list(VALID_THEMES),
        }

    def _validate_setting_update(key: str, value: Any, request: Request) -> Any:
        if key == "theme" and str(value) not in VALID_THEMES:
            raise HTTPException(status_code=400, detail=f"Invalid theme '{value}'.")
        if key == "bg_3d_mode":
            mode_val = str(value).strip().lower()
            if mode_val not in ("juno_3d", "custom_shape", "none"):
                raise HTTPException(status_code=400, detail=f"Invalid bg_3d_mode '{value}'.")
            return mode_val
        if key == "bg_3d_shape":
            shape_val = str(value).strip().lower()
            if shape_val not in ("emblem", "aerogel", "torus", "wordmark"):
                raise HTTPException(status_code=400, detail=f"Invalid bg_3d_shape '{value}'.")
            return shape_val
        if key == "bg_3d_force_mode":
            fm_val = str(value).strip().lower()
            if fm_val not in ("repel", "attract", "vortex"):
                raise HTTPException(status_code=400, detail=f"Invalid bg_3d_force_mode '{value}'.")
            return fm_val
        if key == "bg_3d_scale":
            try:
                num = float(value)
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="bg_3d_scale must be numeric.") from exc
            return round(max(0.5, min(2.0, num)), 2)
        if key == "bg_3d_spread":
            try:
                num = float(value)
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="bg_3d_spread must be numeric.") from exc
            return round(max(0.5, min(2.5, num)), 2)
        if key == "bg_3d_opacity":
            try:
                num = float(value)
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="bg_3d_opacity must be numeric.") from exc
            return round(max(0.15, min(1.0, num)), 2)
        if key == "bg_3d_force_radius":
            try:
                num = int(round(float(value)))
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="bg_3d_force_radius must be numeric.") from exc
            return max(45, min(190, num))
        if key == "tts_rate":
            try:
                num = float(value)
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="tts_rate must be numeric.") from exc
            return round(max(0.6, min(1.6, num)), 2)
        if key == "cross_app_dictation_hotkey":
            hk = str(value).strip().lower()
            if hk not in _VALID_CROSS_APP_HOTKEYS:
                raise HTTPException(status_code=400, detail=f"Invalid dictation hotkey '{value}'.")
            return hk
        if key == "cross_app_dictation_enabled":
            return bool(value)
        if key == "voice_device":
            vd = str(value).strip().lower()
            if vd not in ("auto", "cuda", "cpu"):
                raise HTTPException(status_code=400, detail=f"Invalid voice_device '{value}'. Use auto, cuda, or cpu.")
            return vd
        if key == "musescore_exe_path":
            if not _is_loopback_request(request):
                raise HTTPException(
                    status_code=403,
                    detail="Editing musescore_exe_path is restricted to loopback clients.",
                )
            try:
                return validate_musescore_exe_path(value)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        return value

    @router.put("/settings/{key}")
    def update_setting(key: str, req: SettingUpdateRequest, request: Request) -> dict[str, Any]:
        validated_value = _validate_setting_update(key, req.value, request)
        prev = services.db.get_setting(key, None)
        existed = prev is not None
        updated = services.db.set_setting(key, validated_value)
        if key == "voice_device":
            services.voice.set_device_preference(str(validated_value))
            if services.tts is not None:
                services.tts.set_device_preference(str(validated_value))
        undo_rec = services.undo.record(
            action="update",
            entity_type="setting",
            entity_id=key,
            summary=f"Updated setting '{key}'",
            before={"existed": existed, "value": prev},
            after={"value": validated_value},
        )
        return {"setting": updated, "undo_id": undo_rec["id"]}

    @router.patch("/settings")
    def bulk_update_settings(req: BulkSettingsRequest, request: Request) -> dict[str, Any]:
        validated_pairs = [
            (key, _validate_setting_update(key, value, request))
            for key, value in req.settings.items()
        ]
        undo_ids: list[int] = []
        for key, value in validated_pairs:
            prev = services.db.get_setting(key, None)
            existed = prev is not None
            services.db.set_setting(key, value)
            if key == "voice_device":
                services.voice.set_device_preference(str(value))
                if services.tts is not None:
                    services.tts.set_device_preference(str(value))
            undo_rec = services.undo.record(
                action="update",
                entity_type="setting",
                entity_id=key,
                summary=f"Updated setting '{key}'",
                before={"existed": existed, "value": prev},
                after={"value": value},
            )
            undo_ids.append(int(undo_rec["id"]))
        return {"settings": services.db.get_all_settings(), "undo_ids": undo_ids}

    # ------------------------------------------------------------------
    # Workspaces
    # ------------------------------------------------------------------
    @router.get("/workspaces")
    def list_workspaces() -> dict[str, Any]:
        return {"workspaces": services.db.list_workspaces()}

    @router.post("/workspaces", status_code=201)
    def create_workspace(req: WorkspaceCreateRequest) -> dict[str, Any]:
        try:
            ws = services.db.create_workspace(req.name, color=req.color)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"workspace": ws}

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------
    @router.get("/tasks")
    def list_tasks(
        workspace_id: int | None = Query(default=None),
        include_done: bool = Query(default=True),
    ) -> dict[str, Any]:
        return {"tasks": services.db.list_tasks(workspace_id=workspace_id, include_done=include_done)}

    @router.post("/tasks", status_code=201)
    def create_task(req: TaskCreateRequest) -> dict[str, Any]:
        task = services.db.create_task(
            req.title,
            start_date=req.start_date,
            days=req.days,
            notes=req.notes,
            priority=req.priority,
            color=req.color,
            workspace_id=req.workspace_id,
        )
        undo_rec = services.undo.record(
            action="create",
            entity_type="task",
            entity_id=task["id"],
            summary=f"Created task #{task['id']}: {task['title']}",
            before=None,
            after=task,
        )
        return {"task": task, "undo_id": undo_rec["id"]}

    @router.patch("/tasks/{id}")
    def update_task(id: int, req: TaskUpdateRequest) -> dict[str, Any]:
        before = services.db.get_task(id)
        if before is None:
            raise HTTPException(status_code=404, detail=f"Task #{id} not found.")
        updated = services.db.update_task(id, **req.model_dump(exclude_none=True))
        undo_rec = services.undo.record(
            action="update",
            entity_type="task",
            entity_id=id,
            summary=f"Updated task #{id}: {updated['title']}",
            before=before,
            after=updated,
        )
        return {"task": updated, "undo_id": undo_rec["id"]}

    @router.delete("/tasks/{id}")
    def delete_task(id: int) -> dict[str, Any]:
        before = services.db.get_task(id)
        if before is None:
            raise HTTPException(status_code=404, detail=f"Task #{id} not found.")
        services.db.delete_task(id)
        undo_rec = services.undo.record(
            action="delete",
            entity_type="task",
            entity_id=id,
            summary=f"Deleted task #{id}: {before['title']}",
            before=before,
            after=None,
        )
        return {"deleted": True, "id": id, "undo_id": undo_rec["id"]}

    # ------------------------------------------------------------------
    # Reminders
    # ------------------------------------------------------------------
    @router.get("/reminders")
    def list_reminders(
        workspace_id: int | None = Query(default=None),
        include_done: bool = Query(default=True),
    ) -> dict[str, Any]:
        return {
            "reminders": services.db.list_reminders(workspace_id=workspace_id, include_done=include_done)
        }

    @router.post("/reminders", status_code=201)
    def create_reminder(req: ReminderCreateRequest) -> dict[str, Any]:
        rem = services.db.create_reminder(req.title, req.due_at, workspace_id=req.workspace_id)
        undo_rec = services.undo.record(
            action="create",
            entity_type="reminder",
            entity_id=rem["id"],
            summary=f"Created reminder #{rem['id']}: {rem['title']}",
            before=None,
            after=rem,
        )
        return {"reminder": rem, "undo_id": undo_rec["id"]}

    @router.patch("/reminders/{id}")
    def update_reminder(id: int, req: ReminderUpdateRequest) -> dict[str, Any]:
        before = services.db.get_reminder(id)
        if before is None:
            raise HTTPException(status_code=404, detail=f"Reminder #{id} not found.")
        updated = services.db.update_reminder(id, **req.model_dump(exclude_none=True))
        undo_rec = services.undo.record(
            action="update",
            entity_type="reminder",
            entity_id=id,
            summary=f"Updated reminder #{id}: {updated['title']}",
            before=before,
            after=updated,
        )
        return {"reminder": updated, "undo_id": undo_rec["id"]}

    @router.delete("/reminders/{id}")
    def delete_reminder(id: int) -> dict[str, Any]:
        before = services.db.get_reminder(id)
        if before is None:
            raise HTTPException(status_code=404, detail=f"Reminder #{id} not found.")
        services.db.delete_reminder(id)
        undo_rec = services.undo.record(
            action="delete",
            entity_type="reminder",
            entity_id=id,
            summary=f"Deleted reminder #{id}: {before['title']}",
            before=before,
            after=None,
        )
        return {"deleted": True, "id": id, "undo_id": undo_rec["id"]}

    @router.get("/reminders/notifications")
    def list_reminder_notifications() -> dict[str, Any]:
        return {"notifications": services.ticker.recent_notifications()}

    # ------------------------------------------------------------------
    # Local CPU Voice Input (`faster-whisper`, int8, 0 GB VRAM)
    # ------------------------------------------------------------------
    @router.get("/voice/status")
    def voice_status() -> dict[str, Any]:
        return services.voice.get_status()

    @router.post("/voice/unload")
    def voice_unload() -> dict[str, Any]:
        unloaded_stt = services.voice.unload()
        unloaded_tts = services.tts.unload() if services.tts is not None else False
        return {
            "unloaded_stt": unloaded_stt,
            "unloaded_tts": unloaded_tts,
            "status": services.voice.get_status(),
        }

    @router.post("/voice/transcribe")
    async def voice_transcribe(
        audio: UploadFile = File(...),
        language: str | None = Form(default=None),
    ) -> dict[str, Any]:
        raw = await read_upload_limited(audio, MAX_DEFAULT_UPLOAD_BYTES, "Audio upload")
        suffix = Path(audio.filename or "clip.wav").suffix or ".wav"
        try:
            result = await asyncio.to_thread(
                services.voice.transcribe_bytes,
                raw,
                suffix=suffix,
                language=language,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return result.to_dict()

    # ------------------------------------------------------------------
    # Hybrid Offline TTS (`models/tts/` ONNX + Deterministic Prosody / Browser Fallback)
    # ------------------------------------------------------------------
    @router.get("/voice/tts/status")
    def voice_tts_status() -> dict[str, Any]:
        engine = services.tts or OfflineTTSEngine()
        return engine.get_status()

    @router.post("/voice/tts")
    async def voice_tts_synthesize(req: VoiceTTSRequest) -> dict[str, Any]:
        engine = services.tts or OfflineTTSEngine()
        try:
            return await asyncio.to_thread(
                engine.synthesize,
                req.text,
                voice=req.voice,
                rate=req.rate,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # Workflow Graph
    # ------------------------------------------------------------------
    @router.get("/workflow")
    def get_workflow(workspace_id: int = Query(default=1)) -> dict[str, Any]:
        return {
            "nodes": services.db.list_workflow_nodes(workspace_id=workspace_id),
            "edges": services.db.list_workflow_edges(workspace_id=workspace_id),
        }

    @router.post("/workflow/nodes", status_code=201)
    def create_workflow_node(req: WorkflowNodeCreateRequest) -> dict[str, Any]:
        node = services.db.create_workflow_node(
            req.title,
            kind=req.kind,
            x=req.x,
            y=req.y,
            notes=req.notes,
            color=req.color,
            workspace_id=req.workspace_id,
        )
        undo_rec = services.undo.record(
            action="create",
            entity_type="workflow_node",
            entity_id=node["id"],
            summary=f"Created workflow node #{node['id']}: {node['title']}",
            before=None,
            after=node,
        )
        return {"node": node, "undo_id": undo_rec["id"]}

    @router.patch("/workflow/nodes/{id}")
    def update_workflow_node(id: int, req: WorkflowNodeUpdateRequest) -> dict[str, Any]:
        updated = services.db.update_workflow_node(id, **req.model_dump(exclude_none=True))
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Workflow node #{id} not found.")
        return {"node": updated}

    @router.delete("/workflow/nodes/{id}")
    def delete_workflow_node(id: int) -> dict[str, Any]:
        before = services.db.get_workflow_node(id)
        if before is None:
            raise HTTPException(status_code=404, detail=f"Workflow node #{id} not found.")
        before_with_edges = {
            **before,
            "connected_edges": services.db.list_workflow_edges_for_node(id),
        }
        services.db.delete_workflow_node(id)
        undo_rec = services.undo.record(
            action="delete",
            entity_type="workflow_node",
            entity_id=id,
            summary=f"Deleted workflow node #{id}: {before['title']}",
            before=before_with_edges,
            after=None,
        )
        return {"deleted": True, "id": id, "undo_id": undo_rec["id"]}

    @router.post("/workflow/edges", status_code=201)
    def create_workflow_edge(req: WorkflowEdgeCreateRequest) -> dict[str, Any]:
        try:
            edge = services.db.create_workflow_edge(
                req.source_id,
                req.target_id,
                label=req.label,
                workspace_id=req.workspace_id,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"edge": edge}

    @router.delete("/workflow/edges/{id}")
    def delete_workflow_edge(id: int) -> dict[str, Any]:
        if not services.db.delete_workflow_edge(id):
            raise HTTPException(status_code=404, detail=f"Workflow edge #{id} not found.")
        return {"deleted": True, "id": id}

    # ------------------------------------------------------------------
    # Reversible Accounting Ledger
    # ------------------------------------------------------------------
    @router.get("/ledger/templates")
    def ledger_templates() -> dict[str, Any]:
        return {"templates": services.ledger.get_templates()}

    @router.get("/ledger/entries")
    def list_ledger_entries(
        workspace_id: int = Query(default=1),
        include_reversed: bool = Query(default=True),
    ) -> dict[str, Any]:
        return {
            "entries": services.ledger.list_entries(
                workspace_id=workspace_id,
                include_reversed=include_reversed,
            )
        }

    @router.get("/ledger/summary")
    def ledger_summary(workspace_id: int = Query(default=1)) -> dict[str, Any]:
        return {"summary": services.ledger.summarize(workspace_id=workspace_id)}

    @router.post("/ledger/entries", status_code=201)
    def record_ledger_entry(req: LedgerEntryCreateRequest) -> dict[str, Any]:
        try:
            entry = services.ledger.record_entry(
                kind=req.kind,
                amount_cents=req.amount_cents,
                description=req.description,
                category=req.category,
                account=req.account,
                counter_account=req.counter_account,
                entry_date=req.entry_date,
                currency=req.currency,
                workspace_id=req.workspace_id,
                template_key=req.template_key,
                payee=req.payee,
                tags=req.tags,
                record_undo=True,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"entry": entry, "undo_id": entry.get("undo_id")}

    @router.post("/ledger/entries/{id}/reverse")
    def reverse_ledger_entry(id: int, req: LedgerReverseRequest) -> dict[str, Any]:
        try:
            reversal = services.ledger.reverse_entry(id, reason=req.reason, record_undo=True)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"reversal": reversal, "undo_id": reversal.get("undo_id")}

    # ------------------------------------------------------------------
    # 1-Click Undo Stack
    # ------------------------------------------------------------------
    @router.get("/undo")
    def list_undo(
        limit: int = Query(default=20, ge=1, le=100),
        include_undone: bool = Query(default=False),
    ) -> dict[str, Any]:
        return {"entries": services.undo.list_entries(limit=limit, include_undone=include_undone)}

    @router.post("/undo/last")
    def undo_last() -> dict[str, Any]:
        try:
            res = services.undo.undo_last()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if res is None:
            raise HTTPException(status_code=404, detail="No undoable actions found.")
        return {"result": res}

    @router.post("/undo/{id}")
    def undo_by_id(id: int) -> dict[str, Any]:
        try:
            res = services.undo.undo_by_id(id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"result": res}

    # ------------------------------------------------------------------
    # Memory Notes (Editable Local Memory + FTS5)
    # ------------------------------------------------------------------
    @router.get("/memory")
    def list_or_search_memory(q: str = Query(default="")) -> dict[str, Any]:
        if q.strip():
            return {"notes": services.db.search_memory_notes(q.strip())}
        return {"notes": services.db.list_memory_notes()}

    @router.post("/memory", status_code=201)
    def create_memory(req: MemoryNoteCreateRequest) -> dict[str, Any]:
        note = services.db.create_memory_note(
            req.title,
            req.content,
            tags=req.tags,
            pinned=req.pinned,
        )
        return {"note": note}

    @router.patch("/memory/{id}")
    def update_memory(id: int, req: MemoryNoteUpdateRequest) -> dict[str, Any]:
        updated = services.db.update_memory_note(id, **req.model_dump(exclude_none=True))
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Memory note #{id} not found.")
        return {"note": updated}

    @router.delete("/memory/{id}")
    def delete_memory(id: int) -> dict[str, Any]:
        if not services.db.delete_memory_note(id):
            raise HTTPException(status_code=404, detail=f"Memory note #{id} not found.")
        return {"deleted": True, "id": id}

    # ------------------------------------------------------------------
    # Local Background Music Library (`music/`)
    # ------------------------------------------------------------------
    @router.get("/music")
    def list_music_tracks() -> dict[str, Any]:
        music_dir = services.music_dir
        tracks: list[dict[str, Any]] = []
        if music_dir.is_dir():
            files = sorted(
                (p for p in music_dir.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS),
                key=lambda p: p.name.lower(),
            )
            for f in files:
                tracks.append(
                    {
                        "file": f.name,
                        "name": _format_track_name(f.name),
                        "url": f"/music/{quote(f.name)}",
                        "size_bytes": f.stat().st_size,
                    }
                )
        return {
            "tracks": tracks,
            "count": len(tracks),
            "music_dir": str(music_dir),
        }

    # ------------------------------------------------------------------
    # Dedicated 6-Language Offline RBMT Translator (default 0-AI Matrix + opt-in Deep Offline)
    # ------------------------------------------------------------------
    @router.get("/translate/deep-status")
    def translate_deep_status() -> dict[str, Any]:
        return services.translator.get_deep_status()

    @router.post("/translate")
    def translate_offline(req: TranslateModeRequest) -> dict[str, Any]:
        result = services.translator.translate(
            req.text,
            source_lang=req.source_lang,
            target_lang=req.target_lang,
            mode=req.mode,
        )
        return result.to_dict()

    @router.get("/lexicon")
    def search_lexicon(q: str = Query(default=""), limit: int = Query(default=25, ge=1, le=100)) -> dict[str, Any]:
        entries = services.db.search_lexicon_fts(q.strip(), limit=limit) if q.strip() else []
        return {"entries": entries, "total": services.db.count_lexicon()}

    @router.post("/lexicon", status_code=201)
    def add_lexicon(req: LexiconAddRequest) -> dict[str, Any]:
        entry = services.translator.add_lexicon_word(
            en=req.en,
            tl=req.tl,
            hil=req.hil,
            fr=req.fr,
            es=req.es,
            ja=req.ja,
            ja_romaji=req.ja_romaji,
            pos=req.pos,
            gender=req.gender,
            notes=req.notes,
        )
        return {"entry": entry, "total": services.db.count_lexicon()}

    @router.post("/lexicon/import")
    async def import_lexicon_pack(file: UploadFile = File(...)) -> dict[str, Any]:
        raw = await read_upload_limited(file, MAX_DEFAULT_UPLOAD_BYTES, "Lexicon pack")
        if not raw:
            raise HTTPException(status_code=400, detail="Uploaded lexicon pack is empty.")
        try:
            return services.translator.import_lexicon_pack(raw, filename=file.filename or "lexicon.csv")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # Pure-Algorithm US/UK Grammar Engine (ZERO AI / ZERO JVM)
    # ------------------------------------------------------------------
    @router.post("/grammar/check")
    def grammar_check(req: GrammarCheckRequest) -> dict[str, Any]:
        return services.grammar.check(req.text, dialect=req.dialect, register=req.writing_register)

    @router.post("/grammar/convert-dialect")
    def grammar_convert_dialect(req: DialectConvertRequest) -> dict[str, Any]:
        return services.grammar.convert_dialect(req.text, target_dialect=req.target_dialect)

    @router.get("/grammar/dictionary")
    def list_personal_dictionary() -> dict[str, Any]:
        return {"words": services.grammar.list_dictionary()}

    @router.post("/grammar/dictionary", status_code=201)
    def add_personal_dictionary_word(req: DictionaryAddRequest) -> dict[str, Any]:
        try:
            entry = services.grammar.add_dictionary_word(req.word, notes=req.notes)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"entry": entry, "words": services.grammar.list_dictionary()}

    @router.delete("/grammar/dictionary/{word}")
    def delete_personal_dictionary_word(word: str) -> dict[str, Any]:
        deleted = services.grammar.remove_dictionary_word(word)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Dictionary word '{word}' not found.")
        return {"deleted": True, "word": word, "words": services.grammar.list_dictionary()}

    # ------------------------------------------------------------------
    # Chat History, Daily Brief & SSE Streaming
    # ------------------------------------------------------------------
    @router.get("/chats")
    def list_chats(
        session_id: str = Query(default="default"),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        return {"messages": services.db.list_chats(session_id=session_id, limit=limit)}

    @router.get("/chats/search")
    def search_chats(q: str = Query(..., min_length=1)) -> dict[str, Any]:
        return {"results": services.db.search_chats(q)}

    @router.get("/daily-brief")
    def daily_brief(workspace_id: int = Query(default=1)) -> dict[str, Any]:
        open_tasks = services.db.list_tasks(workspace_id=workspace_id, include_done=False)
        open_reminders = services.db.list_reminders(workspace_id=workspace_id, include_done=False)
        ledger_sum = services.ledger.summarize(workspace_id=workspace_id)
        currency = str(services.db.get_setting("currency", "PHP"))
        return {
            "workspace_id": workspace_id,
            "open_tasks_count": len(open_tasks),
            "open_tasks": open_tasks[:10],
            "open_reminders_count": len(open_reminders),
            "open_reminders": open_reminders[:10],
            "ledger": {
                "currency": currency,
                **ledger_sum,
            },
        }

    @router.post("/chat/stream")
    async def chat_stream(req: ChatStreamRequest) -> StreamingResponse:
        active_model = req.model or str(services.db.get_setting("model", services.ollama.model))
        history_rows = services.db.list_chats(session_id=req.session_id, limit=20)
        history = [{"role": r["role"], "content": r["content"]} for r in history_rows if r["role"] in ("user", "assistant")]

        # Persist user message immediately
        services.db.add_chat_message(
            "user",
            req.message,
            session_id=req.session_id,
            mode=req.mode,
            model=active_model,
        )

        async def event_generator() -> AsyncIterator[str]:
            try:
                if req.mode in ("editor", "translate_polish"):
                    intent = "pure_chat"
                    yield _sse_event("meta", {"intent": req.mode, "session_id": req.session_id, "mode": req.mode})
                    prompt_prefix = (
                        "You are a careful, gentle grammar and clarity editor. Polish the user's text while preserving their voice."
                        if req.mode == "editor"
                        else "You are a bilingual English/Tagalog/Hiligaynon translation polisher. Smooth phrasing naturally without adding commentary."
                    )
                    msgs = [
                        {"role": "system", "content": prompt_prefix},
                        {"role": "user", "content": req.message},
                    ]
                    parts: list[str] = []
                    async with aclosing(
                        services.ollama.stream_chat(msgs, intent="pure_chat", db=None, model=active_model)
                    ) as stream:
                        async for token in stream:
                            parts.append(token)
                            yield _sse_event("token", {"delta": token})
                    final_content = strip_think_blocks("".join(parts)) or "..."
                    saved = services.db.add_chat_message(
                        "assistant",
                        final_content,
                        session_id=req.session_id,
                        mode=req.mode,
                        model=active_model,
                    )
                    yield _sse_event(
                        "done",
                        {
                            "content": final_content,
                            "intent": req.mode,
                            "undo_ids": [],
                            "assistant_message_id": saved["id"],
                        },
                    )
                    return

                intent = classify_intent(req.message, mode=req.mode)
                yield _sse_event("meta", {"intent": intent, "session_id": req.session_id, "mode": req.mode})

                if intent == "pure_chat":
                    # Modelfile Purity: zero system prompt, zero tools, streamed token-by-token
                    conversation = [*history, {"role": "user", "content": req.message}]
                    parts = []
                    async with aclosing(
                        services.ollama.stream_chat(
                            conversation,
                            intent="pure_chat",
                            db=None,
                            model=active_model,
                        )
                    ) as stream:
                        async for token in stream:
                            parts.append(token)
                            yield _sse_event("token", {"delta": token})

                    final_content = strip_think_blocks("".join(parts)) or "..."
                    saved = services.db.add_chat_message(
                        "assistant",
                        final_content,
                        session_id=req.session_id,
                        mode=req.mode,
                        model=active_model,
                    )
                    yield _sse_event(
                        "done",
                        {
                            "content": final_content,
                            "intent": "pure_chat",
                            "undo_ids": [],
                            "assistant_message_id": saved["id"],
                        },
                    )
                    return

                # Routed action intent (`settings` / `workspace` / `ledger`)
                turn = await services.ollama.run_routed_turn(
                    req.message,
                    history,
                    services.db,
                    mode=req.mode,
                    model=active_model,
                )
                for ev in turn.tool_events:
                    yield _sse_event("tool", ev)
                if turn.content:
                    yield _sse_event("token", {"delta": turn.content})

                saved = services.db.add_chat_message(
                    "assistant",
                    turn.content,
                    session_id=req.session_id,
                    mode=req.mode,
                    model=active_model,
                )
                yield _sse_event(
                    "done",
                    {
                        "content": turn.content,
                        "intent": turn.intent,
                        "undo_ids": turn.undo_ids,
                        "assistant_message_id": saved["id"],
                    },
                )
            except Exception as exc:
                yield _sse_event("error", {"message": str(exc) or type(exc).__name__})

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    return router

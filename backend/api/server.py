r"""Shared FastAPI application serving /api/* (REST + SSE), /music, and built Svelte 5 assets.

Used identically by both:
- Web mode:     .\.venv\Scripts\python.exe app_web.py
- Desktop mode: .\.venv\Scripts\pythonw.exe app_desktop.py
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import os
import secrets
from pathlib import Path
from typing import Any, AsyncIterator, Callable
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.core import (
    DEFAULT_DB_PATH,
    DEFAULT_DICTIONARY_DB_PATH,
    DEFAULT_GALLERY_DIR,
    DEFAULT_MEDIA_DIR,
    DEFAULT_RECEIPTS_DIR,
    DEFAULT_TTS_DIR,
    DEFAULT_WHISPER_DIR,
    DecksService,
    DocumentsService,
    GalleryService,
    GrammarEngine,
    JunoDatabase,
    LedgerService,
    LocalVoiceTranscriber,
    MusicStudioService,
    OfflineDictionary,
    OfflineTTSEngine,
    OfflineTranslator,
    OllamaClient,
    ReminderTicker,
    SongsService,
    StudyService,
    UndoManager,
)

from .decks import build_decks_router
from .dictionary import build_dictionary_router
from .documents import build_documents_router
from .gallery import build_gallery_router
from .ledger_api import build_ledger_advanced_router
from .music_studio import build_music_studio_router
from .routes import AppServices, build_api_router
from .songs import build_songs_router
from .study import build_study_router

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
DEFAULT_MUSIC_DIR = ROOT_DIR / "music"


def create_app(
    *,
    mode: str = "web",
    db_path: str | Path = DEFAULT_DB_PATH,
    dictionary_db_path: str | Path | None = None,
    music_dir: str | Path = DEFAULT_MUSIC_DIR,
    gallery_dir: str | Path = DEFAULT_GALLERY_DIR,
    media_dir: str | Path = DEFAULT_MEDIA_DIR,
    receipts_dir: str | Path = DEFAULT_RECEIPTS_DIR,
    whisper_dir: str | Path = DEFAULT_WHISPER_DIR,
    tts_dir: str | Path = DEFAULT_TTS_DIR,
    ollama_client: OllamaClient | None = None,
    voice_transcriber: LocalVoiceTranscriber | None = None,
    on_reminder_due: Callable[[dict[str, Any]], None] | None = None,
    on_shutdown_request: Callable[[], None] | None = None,
    reminder_interval_s: float = 15.0,
    allow_lan: bool = False,
    lan_auth_token: str | None = None,
) -> FastAPI:
    """Create the Juno v2 FastAPI instance for either 'desktop' or 'web' mode."""
    effective_lan_token = ""
    if allow_lan:
        effective_lan_token = (
            lan_auth_token if lan_auth_token is not None else os.environ.get("JUNO_LAN_AUTH_TOKEN", "")
        ).strip()
        if len(effective_lan_token) < 24:
            raise ValueError(
                "Refusing to start in allow_lan=True mode without a >= 24 character lan_auth_token "
                "(or JUNO_LAN_AUTH_TOKEN). Juno enforces loopback-only mode when unauthenticated."
            )
    db = JunoDatabase(db_path)
    resolved_dict_db = (
        Path(dictionary_db_path)
        if dictionary_db_path is not None
        else (DEFAULT_DICTIONARY_DB_PATH if Path(db_path) == DEFAULT_DB_PATH else Path(db_path).parent / "dictionary.db")
    )
    dictionary = OfflineDictionary(resolved_dict_db)
    undo = UndoManager(db)
    ledger = LedgerService(db, undo, receipts_dir=receipts_dir)
    translator = OfflineTranslator(db)
    grammar = GrammarEngine(db, dictionary=dictionary)
    ollama = ollama_client or OllamaClient(model=str(db.get_setting("model", "qwen3:4b")))
    voice_device_pref = str(db.get_setting("voice_device", "auto") or "auto").strip().lower()
    if voice_device_pref not in ("auto", "cuda", "cpu"):
        voice_device_pref = "auto"
    voice = voice_transcriber or LocalVoiceTranscriber(
        model_dir=whisper_dir,
        unload_after=False,
        idle_unload_seconds=240.0,
        device_preference=voice_device_pref,
        offline_only=True,
    )
    tts_engine = OfflineTTSEngine(
        model_dir=tts_dir,
        device_preference=voice_device_pref,
        idle_unload_seconds=240.0,
    )
    ticker = ReminderTicker(db, interval_seconds=reminder_interval_s, on_due=on_reminder_due)
    gallery = GalleryService(db, gallery_dir=gallery_dir)
    documents = DocumentsService(db, gallery_dir=gallery.gallery_dir, media_dir=media_dir)
    decks = DecksService(db, gallery_dir=gallery.gallery_dir, media_dir=documents.media_dir)
    songs = SongsService(db, dictionary=dictionary, media_dir=documents.media_dir)
    study = StudyService(db, gallery_dir=gallery.gallery_dir)

    resolved_music_dir = Path(music_dir)
    resolved_music_dir.mkdir(parents=True, exist_ok=True)
    resolved_gallery_dir = gallery.gallery_dir
    music_studio = MusicStudioService(db, music_dir=resolved_music_dir)

    shutdown_token = secrets.token_urlsafe(32)

    services = AppServices(
        mode=mode,
        db=db,
        undo=undo,
        ledger=ledger,
        translator=translator,
        grammar=grammar,
        ollama=ollama,
        music_dir=resolved_music_dir,
        voice=voice,
        ticker=ticker,
        dictionary=dictionary,
        tts=tts_engine,
        on_shutdown_request=on_shutdown_request,
        shutdown_token=shutdown_token,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        ticker.start()
        try:
            yield
        finally:
            await ticker.stop()
            voice.unload()
            tts_engine.unload()
            db.checkpoint_and_release()
            dictionary.checkpoint_and_release()

    app = FastAPI(title="Juno v2", version="2.0.0", lifespan=lifespan)
    app.state.services = services
    app.state.shutdown_token = shutdown_token

    # Localhost DNS-rebinding protection (default loopback mode)
    if not allow_lan:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=["127.0.0.1", "localhost", "testserver"],
        )

    def _effective_port(scheme: str, port: int | None) -> int:
        if port is not None:
            return int(port)
        return 443 if scheme == "https" else 80

    def _origin_matches_request(origin: str, request: Request) -> bool:
        parsed_origin = urlparse(origin)
        o_scheme = (parsed_origin.scheme or "").lower()
        o_host = (parsed_origin.hostname or "").lower()
        if o_scheme not in ("http", "https") or not o_host:
            return False
        o_port = _effective_port(o_scheme, parsed_origin.port)

        # Allow Vite dev server (:5173) only when explicitly enabled via JUNO_DEV_CORS=1
        if os.environ.get("JUNO_DEV_CORS") == "1" and o_scheme == "http" and o_host in ("127.0.0.1", "localhost") and o_port == 5173:
            return True

        req_host_hdr = (request.headers.get("host") or "").strip()
        if not req_host_hdr:
            return False
        req_scheme = (request.url.scheme or "http").lower()
        parsed_req = urlparse(f"{req_scheme}://{req_host_hdr}")
        r_host = (parsed_req.hostname or "").lower()
        r_port = _effective_port(req_scheme, parsed_req.port)
        return o_scheme == req_scheme and o_host == r_host and o_port == r_port

    # Exact scheme + host + port Origin & cross-site CSRF protection — ALWAYS active even with --allow-lan (V2-H-01)
    @app.middleware("http")
    async def block_cross_site_mutations(request: Request, call_next: Any) -> Any:
        if request.method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
            sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
            if sec_fetch_site == "cross-site":
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Cross-site state-changing requests are blocked."},
                )
            origin = (request.headers.get("origin") or "").strip()
            if origin and not _origin_matches_request(origin, request):
                return JSONResponse(
                    status_code=403,
                    content={"detail": f"Cross-origin request from '{origin}' is blocked."},
                )
        return await call_next(request)

    # Enforce bearer/session auth on all /api/* and private mounts when allow_lan=True
    if allow_lan:
        @app.middleware("http")
        async def enforce_lan_bearer_auth(request: Request, call_next: Any) -> Any:
            path = request.url.path or ""
            protected = (
                path == "/api"
                or path.startswith("/api/")
                or path == "/receipts"
                or path.startswith("/receipts/")
                or path == "/media"
                or path.startswith("/media/")
                or path == "/gallery"
                or path.startswith("/gallery/")
            )
            if protected:
                auth_hdr = (request.headers.get("authorization") or "").strip()
                provided = ""
                if auth_hdr.lower().startswith("bearer "):
                    provided = auth_hdr[7:].strip()
                if not provided:
                    provided = (request.headers.get("x-juno-auth-token") or "").strip()
                if not provided or not secrets.compare_digest(provided, effective_lan_token):
                    return JSONResponse(
                        status_code=401,
                        content={"detail": "LAN mode requires a valid Bearer auth token."},
                    )
            return await call_next(request)

    # Set X-Content-Type-Options: nosniff on static media/receipt/gallery/music mounts (RT-H-04)
    @app.middleware("http")
    async def add_static_nosniff_header(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        path = request.url.path or ""
        if any(
            path == prefix or path.startswith(prefix + "/")
            for prefix in ("/receipts", "/media", "/gallery", "/music")
        ):
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    # Allow Vite dev server (localhost:5173) ONLY when explicitly opted in via JUNO_DEV_CORS=1 (RT-M-04)
    if os.environ.get("JUNO_DEV_CORS") == "1":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.include_router(build_api_router(services))
    app.include_router(build_dictionary_router(dictionary))
    app.include_router(build_ledger_advanced_router(ledger, undo, documents=documents, decks=decks))
    app.include_router(build_gallery_router(gallery))
    app.include_router(build_documents_router(documents))
    app.include_router(build_songs_router(songs))
    app.include_router(build_decks_router(decks))
    app.include_router(build_study_router(study))
    app.include_router(build_music_studio_router(music_studio))
    app.mount("/music", StaticFiles(directory=str(resolved_music_dir)), name="music")
    app.mount("/gallery", StaticFiles(directory=str(resolved_gallery_dir)), name="gallery")
    app.mount("/media", StaticFiles(directory=str(documents.media_dir)), name="media")
    app.mount("/receipts", StaticFiles(directory=str(ledger.receipts_dir)), name="receipts")

    # Serve compiled Svelte 5 static assets when frontend/dist exists.
    if FRONTEND_DIST.is_dir():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(str(FRONTEND_DIST / "index.html"))

        @app.get("/{full_path:path}")
        def spa_fallback(full_path: str) -> FileResponse:
            candidate = (FRONTEND_DIST / full_path).resolve()
            if candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
                return FileResponse(str(candidate))
            return FileResponse(str(FRONTEND_DIST / "index.html"))

    return app

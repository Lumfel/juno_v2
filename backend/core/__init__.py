"""Shared offline core for Juno v2 (`app_desktop.py` and `app_web.py`)."""

from .db import DEFAULT_DB_PATH, DEFAULT_SETTINGS, VALID_THEMES, JunoDatabase
from .decks import DECK_THEMES, VALID_DECK_THEMES, VALID_SLIDE_LAYOUTS, DecksService
from .dictionary import (
    DEFAULT_DICTIONARY_DB_PATH,
    DICTIONARY_LANGS,
    OfflineDictionary,
    lemmatize_word,
)
from .documents import DEFAULT_MEDIA_DIR, DOCUMENT_TEMPLATES, DocumentsService
from .gallery import (
    DEFAULT_GALLERY_DIR,
    DEFAULT_GALLERY_SETTINGS,
    GalleryService,
)
from .grammar import CATEGORY_COLORS, GrammarEngine, GrammarFinding, compute_readability
from .grammar_nlp import SymSpellIndex, ViterbiPOSTagger
from .info import AppInfo, get_app_info
from .ledger import ACCOUNTING_TEMPLATES, DEFAULT_RECEIPTS_DIR, LedgerService, UndoManager
from .ledger_advanced import LedgerAdvancedService
from .ledger_automation import LedgerAutomationService
from .ledger_excel import export_csv_bytes, export_excel_workbook_bytes
from .ledger_reports import LedgerReportsService
from .music_studio import (
    DEFAULT_MUSIC_EXPORT_DIR,
    INSTRUMENT_META,
    INSTRUMENTS,
    ORCHESTRA_SECTIONS,
    STARTER_TEMPLATES,
    MusicStudioService,
    generate_musicxml_4,
    parse_juno_sheet,
    render_sheet_to_wav_bytes,
    rows_to_sheet_code,
    sheet_code_to_rows,
    sheet_code_to_rows_with_meta,
    validate_musescore_exe_path,
)
from .ollama import (
    OLLAMA_BASE_URL,
    THINK_OFF,
    THINK_SWITCH,
    ChatTurnResult,
    OllamaClient,
    ThinkStreamFilter,
    ToolExecutor,
    classify_intent,
    strip_think_blocks,
    tools_for_intent,
)
from .reminders_ticker import ReminderTicker
from .songs import SongsService, count_line_syllables, find_offline_rhymes
from .study import StudyService, compute_sm2, parse_cloze
from .system_fonts import FALLBACK_FONTS, list_system_fonts
from .translator import SUPPORTED_LANGUAGES, OfflineTranslator, TranslationResult
from .tts import (
    DEFAULT_TTS_DIR,
    OfflineTTSEngine,
    ProsodyClause,
    normalize_text_for_tts,
    resolve_tts_model_path,
    split_prosody_clauses,
)
from .voice import DEFAULT_WHISPER_DIR, LocalVoiceTranscriber, VoiceTranscriptionResult

__all__ = [
    "ACCOUNTING_TEMPLATES",
    "AppInfo",
    "CATEGORY_COLORS",
    "ChatTurnResult",
    "DEFAULT_DB_PATH",
    "DEFAULT_DICTIONARY_DB_PATH",
    "DEFAULT_GALLERY_DIR",
    "DEFAULT_GALLERY_SETTINGS",
    "DEFAULT_MEDIA_DIR",
    "DEFAULT_MUSIC_EXPORT_DIR",
    "DEFAULT_RECEIPTS_DIR",
    "DEFAULT_SETTINGS",
    "DEFAULT_TTS_DIR",
    "DEFAULT_WHISPER_DIR",
    "DECK_THEMES",
    "DICTIONARY_LANGS",
    "DOCUMENT_TEMPLATES",
    "DecksService",
    "DocumentsService",
    "GalleryService",
    "GrammarEngine",
    "GrammarFinding",
    "INSTRUMENTS",
    "JunoDatabase",
    "LedgerAdvancedService",
    "LedgerAutomationService",
    "LedgerReportsService",
    "LedgerService",
    "LocalVoiceTranscriber",
    "MusicStudioService",
    "OLLAMA_BASE_URL",
    "OfflineDictionary",
    "OfflineTTSEngine",
    "OfflineTranslator",
    "ProsodyClause",
    "ReminderTicker",
    "STARTER_TEMPLATES",
    "lemmatize_word",
    "SUPPORTED_LANGUAGES",
    "SongsService",
    "StudyService",
    "SymSpellIndex",
    "FALLBACK_FONTS",
    "list_system_fonts",
    "THINK_OFF",
    "ViterbiPOSTagger",
    "THINK_SWITCH",
    "ThinkStreamFilter",
    "ToolExecutor",
    "TranslationResult",
    "UndoManager",
    "VALID_DECK_THEMES",
    "VALID_SLIDE_LAYOUTS",
    "VALID_THEMES",
    "VoiceTranscriptionResult",
    "classify_intent",
    "compute_readability",
    "compute_sm2",
    "export_csv_bytes",
    "export_excel_workbook_bytes",
    "get_app_info",
    "normalize_text_for_tts",
    "parse_cloze",
    "parse_juno_sheet",
    "render_sheet_to_wav_bytes",
    "resolve_tts_model_path",
    "split_prosody_clauses",
    "strip_think_blocks",
    "tools_for_intent",
]

"""6-Language Offline Pure-Matrix & RBMT Translator (`EN`, `TL`, `HIL`, `FR`, `ES`, `JA`, zero AI)."""

from .clause_tree import ClauseNode, segment_clauses
from .deep_offline import DEFAULT_TRANSLATOR_MODEL_DIR, MADLAD_LANG_TAGS, DeepOfflineTranslator
from .engine import SUPPORTED_LANGUAGES, LangCode, MorphemeToken, OfflineTranslator, TranslationResult
from .matrix_transfer import AustronesianRoleTagger, disambiguate_sense_ppmi
from .morphology_matrix import MorphFeatureVector, decompose_austronesian_matrix, sort_enclitic_cluster

__all__ = [
    "AustronesianRoleTagger",
    "ClauseNode",
    "DEFAULT_TRANSLATOR_MODEL_DIR",
    "DeepOfflineTranslator",
    "LangCode",
    "MADLAD_LANG_TAGS",
    "MorphFeatureVector",
    "MorphemeToken",
    "OfflineTranslator",
    "SUPPORTED_LANGUAGES",
    "TranslationResult",
    "decompose_austronesian_matrix",
    "disambiguate_sense_ppmi",
    "segment_clauses",
    "sort_enclitic_cluster",
]

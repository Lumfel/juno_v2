"""Matrix-Based Sense Disambiguation, Viterbi Role Tagging & Permutation Reordering (0 AI).

Implements three explicit mathematical matrices for Filipino (`tl`),
Hiligaynon (`hil`), and English (`en`):
1. Sparse PPMI / Co-occurrence Context Matrix `W` (`ContextDisambiguator`)
   to disambiguate polysemous roots (`basa`, `kita`, `bata`, `sulat`, `tubig`,
   `dala`, `araw`/`adlaw`, `mahal`) cleanly in context.
2. Viterbi POS / Focus-Role Transition Matrix `T` (`AustronesianRoleTagger`)
   assigning clause-level syntactic roles (`PRED_V`, `PRED_ADJ`, `NEG`,
   `EXIST`, `SUBJ_ANG`, `OBJ_NG`, `OBL_SA`, `ENCLITIC`, `WH`, `LINKER`, `ADV`).
3. Constituent Reordering Permutation Matrix `P` (`apply_clause_permutation`)
   mapping Austronesian predicate-initial (`VSO`/`VOS`, patient-focus,
   negative, existential, interrogative, predicate-adjective) clauses into
   natural English `SVO`, English into natural Austronesian, and direct
   `tl <-> hil` transfer without English pivot loss.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .morphology_matrix import ENCLITIC_MATRIX, ENCLITIC_SET, map_enclitic, sort_enclitic_cluster

# ----------------------------------------------------------------------
# 1. Sparse PPMI / Co-occurrence Context Matrix for Polysemous Roots
#    Format: root -> list of SenseProfile(en, tl, hil, pos, prior, affix_boost, context_ppmi)
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class SenseProfile:
    en: str
    tl: str
    hil: str
    pos: str
    prior: float
    affix_boost: float          # added when token carries verbal affixes
    noun_marker_boost: float    # added when preceded by `ang`/`ng`/`sang`/`isang`/`isa ka`
    context_ppmi: dict[str, float]


POLYSEMY_PPMI_MATRIX: dict[str, tuple[SenseProfile, ...]] = {
    "basa": (
        SenseProfile(
            en="read", tl="basa", hil="basa", pos="verb",
            prior=0.55, affix_boost=3.5, noun_marker_boost=-1.2,
            context_ppmi={
                "libro": 3.0, "aklat": 3.0, "sulat": 2.4, "liham": 2.5, "kwento": 2.4,
                "sugilanon": 2.4, "balita": 2.3, "dokumento": 2.2, "ulat": 2.2,
                "aralin": 2.2, "leksyon": 2.2, "paaralan": 1.4, "eskwelahan": 1.4, "guro": 1.6,
                "estudyante": 1.8, "book": 3.0, "letter": 2.5, "story": 2.4, "news": 2.2,
            },
        ),
        SenseProfile(
            en="wet", tl="basa", hil="basa", pos="adjective",
            prior=0.45, affix_boost=-2.5, noun_marker_boost=0.4,
            context_ppmi={
                "ulan": 3.2, "tubig": 3.0, "damit": 3.2, "bayo": 3.2, "sapatos": 2.8,
                "daan": 2.8, "dalan": 2.8, "lupa": 2.4, "duta": 2.4, "buhangin": 2.2,
                "kamay": 2.0, "kamot": 2.0, "sobra": 1.6, "gid": 1.8, "bagyo": 2.6,
                "mabaskog": 2.2, "malakas": 1.8, "dagat": 2.2, "ilog": 2.2, "suba": 2.2,
                "papel": 1.0, "bag": 1.6, "rain": 3.2, "water": 3.0, "clothes": 3.2,
            },
        ),
    ),
    "kita": (
        SenseProfile(
            en="see", tl="kita", hil="kita", pos="verb",
            prior=0.40, affix_boost=3.2, noun_marker_boost=-1.5,
            context_ppmi={
                "mata": 2.8, "kaibigan": 2.2, "abyan": 2.2, "bukas": 2.0, "bwas": 2.0,
                "doon": 1.8, "didto": 1.8, "palengke": 1.8, "tiangge": 1.8, "merkado": 1.8, "kahapon": 1.8,
            },
        ),
        SenseProfile(
            en="earnings", tl="kita", hil="kita", pos="noun",
            prior=0.25, affix_boost=-2.0, noun_marker_boost=2.6,
            context_ppmi={
                "pera": 3.2, "kwarta": 3.2, "trabaho": 2.8, "obra": 2.8, "negosyo": 3.4,
                "malaki": 2.5, "dako": 2.5, "maliit": 2.2, "gamay": 2.2, "tindahan": 2.6,
                "benta": 2.8, "baligya": 2.8, "buwan": 2.0, "bulan": 2.0, "araw": 1.6, "presyo": 2.2,
            },
        ),
        SenseProfile(
            en="we", tl="tayo", hil="kita", pos="pronoun",
            prior=0.45, affix_boost=-3.0, noun_marker_boost=-2.0,
            context_ppmi={
                "kaon": 2.0, "lakat": 2.0, "kadto": 2.0, "obra": 1.6, "tuon": 1.8,
                "tanan": 2.2, "upod": 2.0, "subong": 1.5, "bwas": 1.5, "sang": 1.5,
            },
        ),
    ),
    "bata": (
        SenseProfile(
            en="child", tl="bata", hil="bata", pos="noun",
            prior=1.80, affix_boost=-1.0, noun_marker_boost=1.0,
            context_ppmi={
                "paaralan": 2.8, "eskwelahan": 2.8, "nanay": 2.8, "iloy": 2.8,
                "tatay": 2.8, "amay": 2.8, "pamilya": 2.4, "laro": 2.6, "hampang": 2.6,
                "guro": 2.4, "manunudlo": 2.4, "masaya": 1.8, "malipayon": 1.8,
                "kain": 1.8, "kaon": 1.8, "lakad": 1.8, "lakat": 1.8, "aral": 2.0, "tuon": 2.0,
                "libro": 2.0, "basa": 1.6, "bugas": 1.6, "kanin": 1.6, "kan-on": 1.6,
                "merkado": 1.6, "palengke": 1.6, "bili": 1.6, "bakal": 1.6,
            },
        ),
        SenseProfile(
            en="robe", tl="bata", hil="bata", pos="noun",
            prior=-0.60, affix_boost=-1.5, noun_marker_boost=0.2,
            context_ppmi={
                "suot": 4.0, "suksok": 4.0, "seda": 3.5, "tela": 3.2, "pajama": 3.4,
                "banyo": 3.2, "tuwalya": 3.2, "laba": 3.0, "plantsa": 3.0, "puti": 1.8,
            },
        ),
    ),
    "sulat": (
        SenseProfile(
            en="write", tl="sulat", hil="sulat", pos="verb",
            prior=0.60, affix_boost=3.4, noun_marker_boost=-1.5,
            context_ppmi={
                "papel": 2.2, "panulat": 2.6, "bolpen": 2.6, "kwento": 2.2, "sugilanon": 2.2,
                "tula": 2.2, "binalaybay": 2.2, "dokumento": 2.0, "ulat": 2.0,
            },
        ),
        SenseProfile(
            en="letter", tl="liham", hil="sulat", pos="noun",
            prior=0.40, affix_boost=-2.0, noun_marker_boost=2.8,
            context_ppmi={
                "padala": 3.0, "tanggap": 2.8, "baton": 2.8, "basa": 2.4, "nanay": 1.8,
                "iloy": 1.8, "kaibigan": 2.0, "abyan": 2.0, "mula": 2.2, "halin": 2.2,
                "mahaba": 2.0, "malaba": 2.0,
            },
        ),
    ),
    "dala": (
        SenseProfile(
            en="bring", tl="dala", hil="dala", pos="verb",
            prior=0.65, affix_boost=3.0, noun_marker_boost=-1.2,
            context_ppmi={
                "pagkain": 2.2, "pagkaon": 2.2, "libro": 2.2, "tubig": 2.0,
                "regalo": 2.5, "bahay": 1.8, "balay": 1.8, "paaralan": 1.8, "eskwelahan": 1.8,
            },
        ),
        SenseProfile(
            en="load", tl="dala", hil="dala", pos="noun",
            prior=0.35, affix_boost=-2.0, noun_marker_boost=2.4,
            context_ppmi={
                "mabigat": 3.4, "mabug-at": 3.4, "magaan": 3.0, "mamag-an": 3.0,
                "bag": 2.6, "malaki": 2.0, "dako": 2.0,
            },
        ),
    ),
    "araw": (
        SenseProfile(
            en="day", tl="araw", hil="adlaw", pos="noun",
            prior=0.65, affix_boost=0.0, noun_marker_boost=0.2,
            context_ppmi={
                "maganda": 2.2, "maayo": 2.2, "ngayon": 2.4, "subong": 2.4,
                "bukas": 2.2, "bwas": 2.2, "kahapon": 2.2, "linggo": 2.4, "buwan": 2.4, "taon": 2.4,
            },
        ),
        SenseProfile(
            en="sun", tl="araw", hil="adlaw", pos="noun",
            prior=0.35, affix_boost=0.0, noun_marker_boost=0.4,
            context_ppmi={
                "mainit": 3.2, "langit": 3.0, "ulap": 2.8, "panganod": 2.8,
                "liwanag": 3.0, "kapawa": 3.0, "maliwanag": 2.8, "masanag": 2.8,
                "buwan": 1.2, "bituin": 2.4, "bituon": 2.4,
            },
        ),
    ),
    "adlaw": (
        SenseProfile(
            en="day", tl="araw", hil="adlaw", pos="noun",
            prior=0.65, affix_boost=0.0, noun_marker_boost=0.2,
            context_ppmi={
                "maayo": 2.2, "subong": 2.4, "bwas": 2.2, "kahapon": 2.2,
                "semana": 2.4, "bulan": 2.4, "tuig": 2.4,
            },
        ),
        SenseProfile(
            en="sun", tl="araw", hil="adlaw", pos="noun",
            prior=0.35, affix_boost=0.0, noun_marker_boost=0.4,
            context_ppmi={
                "mainit": 3.2, "langit": 3.0, "panganod": 2.8, "kapawa": 3.0,
                "masanag": 2.8, "bituon": 2.4,
            },
        ),
    ),
    "mahal": (
        SenseProfile(
            en="love", tl="mahal", hil="palangga", pos="verb",
            prior=0.60, affix_boost=2.5, noun_marker_boost=-1.5,
            context_ppmi={
                "kita": 3.5, "pamilya": 2.8, "nanay": 2.8, "tatay": 2.8,
                "kaibigan": 2.6, "puso": 2.6, "buhay": 2.2, "ako": 2.0, "ikaw": 2.4,
            },
        ),
        SenseProfile(
            en="expensive", tl="mahal", hil="mahal", pos="adjective",
            prior=0.40, affix_boost=-1.5, noun_marker_boost=0.5,
            context_ppmi={
                "presyo": 3.5, "pera": 3.0, "kwarta": 3.0, "bili": 2.8, "bakal": 2.8,
                "palengke": 2.8, "tiangge": 2.8, "tindahan": 2.8, "bahay": 2.0, "kotse": 2.6,
                "damit": 2.4, "sapatos": 2.4, "pagkain": 2.0, "sobra": 1.6, "gid": 1.6,
            },
        ),
    ),
}


def disambiguate_sense_ppmi(
    root: str,
    *,
    source_lang: str,
    affixes: list[str],
    prev_surface: str,
    context_roots: set[str],
    is_clause_initial: bool = False,
    next_surface: str = "",
    has_clause_verb: bool = False,
) -> SenseProfile | None:
    """Score candidate senses via Sparse PPMI Context Matrix `W` + affix/marker/role evidence."""
    r_low = root.lower()
    profiles = POLYSEMY_PPMI_MATRIX.get(r_low)
    if not profiles:
        return None

    has_verbal_affix = any(
        a.startswith(("nag", "mag", "gin", "<um>", "<in>", "naka", "maka", "ipa")) or a in ("-in", "-on", "-an", "-han")
        for a in affixes
    )
    prev_low = prev_surface.lower()
    next_low = next_surface.lower()
    after_noun_marker = prev_low in ("ang", "ng", "sang", "isang", "isa", "mga", "aking", "akon", "iyong", "imo", "kanyang", "iya")
    after_agent_marker = prev_low in ("ng", "sang", "ni")

    best_prof: SenseProfile | None = None
    best_score = -1e9
    for prof in profiles:
        if r_low == "kita" and prof.pos == "pronoun":
            if source_lang == "tl" and prev_low not in ("mahal", "gusto", "tulong"):
                continue
        score = prof.prior
        if has_verbal_affix:
            score += prof.affix_boost
        if after_noun_marker:
            score += prof.noun_marker_boost

        # `basa`: bare unaffixed predicate/modifier is `wet`; affixed form is `read`
        if r_low == "basa" and not has_verbal_affix:
            is_pred_wet_pos = (
                is_clause_initial
                or prev_low in ("hindi", "indi", "wala", "na", "nga", "sobra", "medyo")
                or next_low in ("ang", "gid", "talaga", "na", "pa", "man", "din", "rin", "gihapon")
            )
            if is_pred_wet_pos and prev_low not in ("gusto", "nais", "luyag", "pwede", "dapat"):
                if prof.en == "wet":
                    score += 2.6
                elif prof.en == "read":
                    score -= 1.6
        elif is_clause_initial and prof.pos == "adjective" and not has_verbal_affix:
            score += 0.6

        # `bata`: animate agent after `ng`/`sang`/`ni` (or topic with a verb) is `child`, never `robe`
        if r_low == "bata" and (after_agent_marker or (prev_low == "ang" and has_clause_verb)):
            if context_roots.isdisjoint({"suot", "suksok", "laba", "plantsa", "tuwalya", "banyo"}):
                if prof.en == "child":
                    score += 3.0
                elif prof.en == "robe":
                    score -= 2.0

        for ctx in context_roots:
            if ctx in prof.context_ppmi:
                score += prof.context_ppmi[ctx]
        if score > best_score:
            best_score = score
            best_prof = prof
    return best_prof


# ----------------------------------------------------------------------
# 2. Viterbi POS / Focus-Role Transition Matrix `T` for Austronesian Clauses
# ----------------------------------------------------------------------
AUSTRO_ROLES: tuple[str, ...] = (
    "WH",         # interrogative (bakit, ngaa, ano, saan, diin)
    "NEG",        # negator (hindi, indi, wala, huwag)
    "EXIST",      # existential (may, mayroon, may ara, walang)
    "PRED_V",     # predicate verb
    "PRED_ADJ",   # predicate adjective
    "MARKER_ANG", # nominative/topic marker (`ang`, `si`, `sina`)
    "MARKER_NG",  # genitive/object marker (`ng`, `sang`, `ni`)
    "MARKER_SA",  # oblique/locative marker (`sa`, `kay`)
    "SUBJ",       # nominative pronoun or topic NP head
    "OBJ",        # object / agent NP head
    "OBL",        # oblique / location NP head
    "ENCLITIC",   # second-position clitic (`na`, `pa`, `lang`, `gid`, `man`, `gali`, `kuno`, `ba`, `po`)
    "LINKER",     # `na` / `nga`
    "ADV",        # adverbial / time word
    "OTHER",
)

_ROLE_TRANSITIONS: dict[str, dict[str, float]] = {
    "<START>": {"PRED_V": 0.28, "NEG": 0.16, "EXIST": 0.12, "WH": 0.12, "PRED_ADJ": 0.12, "MARKER_ANG": 0.08, "SUBJ": 0.06, "ADV": 0.06},
    "WH": {"NEG": 0.20, "PRED_V": 0.30, "SUBJ": 0.15, "ENCLITIC": 0.12, "MARKER_ANG": 0.12, "EXIST": 0.08},
    "NEG": {"SUBJ": 0.28, "ENCLITIC": 0.20, "PRED_V": 0.24, "PRED_ADJ": 0.16, "MARKER_NG": 0.08, "OBJ": 0.04},
    "EXIST": {"OBJ": 0.42, "MARKER_NG": 0.18, "ENCLITIC": 0.16, "PRED_ADJ": 0.12, "SUBJ": 0.08, "MARKER_SA": 0.04},
    "PRED_V": {"SUBJ": 0.34, "ENCLITIC": 0.20, "MARKER_ANG": 0.16, "MARKER_NG": 0.14, "MARKER_SA": 0.10, "ADV": 0.06},
    "PRED_ADJ": {"ENCLITIC": 0.24, "MARKER_ANG": 0.32, "SUBJ": 0.20, "LINKER": 0.14, "MARKER_SA": 0.06, "ADV": 0.04},
    "MARKER_ANG": {"SUBJ": 0.62, "PRED_ADJ": 0.22, "OBJ": 0.10, "OTHER": 0.06},
    "MARKER_NG": {"OBJ": 0.64, "PRED_ADJ": 0.18, "SUBJ": 0.10, "OTHER": 0.08},
    "MARKER_SA": {"OBL": 0.68, "PRED_ADJ": 0.14, "OBJ": 0.10, "OTHER": 0.08},
    "SUBJ": {"ENCLITIC": 0.22, "PRED_V": 0.22, "MARKER_NG": 0.20, "MARKER_SA": 0.16, "PRED_ADJ": 0.10, "ADV": 0.06, "LINKER": 0.04},
    "OBJ": {"MARKER_ANG": 0.24, "MARKER_SA": 0.26, "ADV": 0.16, "ENCLITIC": 0.14, "SUBJ": 0.10, "LINKER": 0.10},
    "OBL": {"ADV": 0.28, "MARKER_SA": 0.18, "MARKER_NG": 0.14, "ENCLITIC": 0.14, "SUBJ": 0.14, "OTHER": 0.12},
    "ENCLITIC": {"ENCLITIC": 0.22, "SUBJ": 0.20, "PRED_V": 0.20, "MARKER_ANG": 0.16, "MARKER_NG": 0.12, "MARKER_SA": 0.06, "ADV": 0.04},
    "LINKER": {"PRED_ADJ": 0.30, "SUBJ": 0.25, "OBJ": 0.25, "PRED_V": 0.15, "OTHER": 0.05},
    "ADV": {"PRED_V": 0.28, "SUBJ": 0.20, "MARKER_ANG": 0.16, "MARKER_SA": 0.14, "NEG": 0.10, "ENCLITIC": 0.12},
    "OTHER": {"OTHER": 0.20, "SUBJ": 0.20, "OBJ": 0.20, "MARKER_SA": 0.20, "ADV": 0.20},
}

_ANG_PRONOUNS = {"ako", "ikaw", "ka", "siya", "tayo", "kami", "kita", "sila"}
_NG_PRONOUNS = {"ko", "mo", "niya", "namin", "natin", "nila", "namon", "naton"}
_WH_WORDS = {"ano", "sino", "sin-o", "saan", "diin", "kailan", "san-o", "bakit", "ngaa", "paano"}
_NEG_WORDS = {"hindi", "indi", "wala", "huwag"}


class AustronesianRoleTagger:
    """Viterbi decoder assigning Austronesian clause roles using Transition Matrix `T`."""

    def __init__(self) -> None:
        self._floor = math.log(1e-4)
        self.t_log: dict[str, dict[str, float]] = {
            prev: {r: math.log(dist.get(r, 0.005)) for r in AUSTRO_ROLES}
            for prev, dist in _ROLE_TRANSITIONS.items()
        }

    def _emit(self, tok: Any) -> dict[str, float]:
        sc = {r: self._floor for r in AUSTRO_ROLES}
        surf = tok.surface.lower()
        pos = tok.pos.lower()

        if surf in _WH_WORDS or pos == "interrogative":
            sc["WH"] = math.log(0.92)
        elif surf in _NEG_WORDS:
            sc["NEG"] = math.log(0.90)
        elif surf in ("may", "mayroon", "walang"):
            sc["EXIST"] = math.log(0.90)
        elif surf in ("ang", "si", "sina"):
            sc["MARKER_ANG"] = math.log(0.92)
        elif surf in ("ng", "sang", "sing", "ni", "nina"):
            sc["MARKER_NG"] = math.log(0.92)
        elif surf in ("sa", "kay", "kina"):
            sc["MARKER_SA"] = math.log(0.92)
        elif surf == "nga":
            sc["LINKER"] = math.log(0.92)
        elif surf in ENCLITIC_SET:
            sc["ENCLITIC"] = math.log(0.84)
            if surf == "na":
                sc["LINKER"] = math.log(0.32)
        elif surf in _ANG_PRONOUNS:
            sc["SUBJ"] = math.log(0.88)
        elif surf in _NG_PRONOUNS:
            sc["OBJ"] = math.log(0.56)
            sc["SUBJ"] = math.log(0.40)
        elif pos == "verb":
            sc["PRED_V"] = math.log(0.88)
        elif pos == "adjective":
            sc["PRED_ADJ"] = math.log(0.82)
            sc["ADV"] = math.log(0.14)
        elif pos == "adverb":
            sc["ADV"] = math.log(0.84)
        elif pos == "noun":
            sc["SUBJ"] = math.log(0.38)
            sc["OBJ"] = math.log(0.38)
            sc["OBL"] = math.log(0.36)
        else:
            sc["OTHER"] = math.log(0.65)
            sc["OBJ"] = math.log(0.25)
        return sc

    def tag(self, tokens: list[Any]) -> list[str]:
        if not tokens:
            return []
        n = len(tokens)
        dp: list[dict[str, float]] = [{} for _ in range(n)]
        bp: list[dict[str, str]] = [{} for _ in range(n)]

        e0 = self._emit(tokens[0])
        for r in AUSTRO_ROLES:
            dp[0][r] = self.t_log["<START>"][r] + e0[r]
            bp[0][r] = "<START>"

        for i in range(1, n):
            em = self._emit(tokens[i])
            pdp = dp[i - 1]
            for curr in AUSTRO_ROLES:
                best_s = -1e18
                best_p = "OTHER"
                ec = em[curr]
                for prev in AUSTRO_ROLES:
                    val = pdp[prev] + self.t_log[prev][curr] + ec
                    if val > best_s:
                        best_s = val
                        best_p = prev
                dp[i][curr] = best_s
                bp[i][curr] = best_p

        best_last = max(AUSTRO_ROLES, key=lambda r: dp[n - 1][r])
        seq = [""] * n
        seq[n - 1] = best_last
        for i in range(n - 1, 0, -1):
            seq[i - 1] = bp[i][seq[i]]
        return seq


# ----------------------------------------------------------------------
# 3. Constituent Reordering Permutation Matrix `P`
# ----------------------------------------------------------------------
# Each slot name maps to an ordered permutation vector for target realization:
# Slots: WH, EXIST, SUBJ, NEG, ENCL_PRE, VERB, ADJ_PRED, OBJ, OBL, ENCL_POST, ADV
PERMUTATION_MATRIX: dict[str, tuple[str, ...]] = {
    "austro_to_en_vso": ("WH", "SUBJ", "ENCL_PRE", "VERB", "OBJ", "OBL", "ADV", "ENCL_POST"),
    "austro_to_en_pat": ("WH", "OBJ", "ENCL_PRE", "VERB", "SUBJ", "OBL", "ADV", "ENCL_POST"),
    "austro_to_en_adj": ("WH", "SUBJ", "GEN_MOD", "COPULA", "NEG_INLINE", "ENCL_PRE", "ADJ_PRED", "OBL", "ADV", "ENCL_POST"),
    "austro_to_en_exist": ("WH", "EXIST", "OBJ", "OBL", "ADV", "ENCL_POST"),
    "austro_to_en_possess": ("WH", "SUBJ", "EXIST_HAVE", "OBJ", "OBL", "ADV", "ENCL_POST"),
    "en_to_austro_vso": ("WH", "NEG", "VERB", "SUBJ", "ENCL_PRE", "OBJ", "OBL", "ADV", "ENCL_POST"),
}


def _make_tok(token_cls: type, surface: str, target: str, pos: str = "marker", aspect: str = "base") -> Any:
    return token_cls(surface=surface, root=surface, pos=pos, target_lemma=target, aspect=aspect)


def _extract_np_chunk(tokens: list[Any], start: int, include_det: bool = False) -> tuple[list[Any], int]:
    """Consume a marker-led NP (e.g. `ang malaking bahay`, `ang bata`, `sa eskwelahan`)."""
    n = len(tokens)
    out: list[Any] = []
    i = start
    if include_det and i < n:
        out.append(tokens[i])
        i += 1
    else:
        i += 1  # skip marker itself
    while i < n:
        t = tokens[i]
        low = t.surface.lower()
        if t.is_punct or low in ("ang", "ng", "sang", "sa", "si", "ni", "kay") or low in ENCLITIC_SET:
            break
        if t.pos == "verb" and out and not (len(out) == 1 and out[0].surface.lower() in ("ang", "ng", "sang", "sa", "si")):
            break
        if low in ("na", "nga"):
            i += 1
            continue
        out.append(t)
        i += 1
        # Attach immediately following nested relative placeholder (`__REL_0__`) to its head noun
        if i < n and tokens[i].surface.startswith("__REL_"):
            out.append(tokens[i])
            i += 1
            break
        # Stop after consuming head noun unless followed by a linker + modifier
        if t.pos == "noun" and (i >= n or tokens[i].surface.lower() not in ("na", "nga")):
            break
    return out, i


def permute_austronesian_to_english(
    tokens: list[Any],
    token_cls: type,
    tagger: AustronesianRoleTagger,
) -> tuple[list[Any], str]:
    """Apply Viterbi Role Tagging + Permutation Matrix `P` to transform a TL/HIL clause to EN SVO."""
    if not tokens:
        return [], "linear"

    roles = tagger.tag(tokens)
    n = len(tokens)

    # Check if clause has enough Austronesian structure to run matrix permutation
    # A verb preceded directly by a nominal marker (`ang obra`, `sa pagkain`) is a noun phrase, not the clause verb
    def _is_clause_verb(idx: int) -> bool:
        if tokens[idx].pos != "verb":
            return False
        if idx > 0 and tokens[idx - 1].surface.lower() in ("ang", "ng", "sang", "sa", "si", "isang", "mga"):
            return False
        return True

    has_verb = any(_is_clause_verb(idx) for idx in range(n))
    has_neg = any(t.surface.lower() in _NEG_WORDS for t in tokens[:3])
    has_exist = tokens[0].surface.lower() in ("may", "mayroon", "walang") or (
        n >= 2 and tokens[0].surface.lower() == "wala" and tokens[1].surface.lower() in ("sang", "sing")
    )
    has_wh = tokens[0].surface.lower() in _WH_WORDS
    has_ba = any(t.surface.lower() == "ba" for t in tokens)
    has_pred_adj = (not has_verb) and any(r == "PRED_ADJ" or tokens[idx].pos == "adjective" for idx, r in enumerate(roles[:3])) and any(
        r in ("MARKER_ANG", "SUBJ") or tokens[idx].surface.lower() in _ANG_PRONOUNS for idx, r in enumerate(roles[1:], start=1)
    )

    if not (has_verb or has_neg or has_exist or has_wh or has_pred_adj):
        return tokens, "linear"

    # Extract slots cleanly
    slots: dict[str, list[Any]] = {
        "WH": [], "EXIST": [], "EXIST_HAVE": [], "SUBJ": [], "GEN_MOD": [], "COPULA": [],
        "NEG": [], "NEG_INLINE": [], "ENCL_PRE": [], "VERB": [], "ADJ_PRED": [],
        "OBJ": [], "OBL": [], "ADV": [], "ENCL_POST": [],
    }

    neg_kind = ""  # "hindi" | "indi" | "wala" | "huwag"
    is_patient_focus = False
    is_exist_neg = False
    agent_pron_tok: Any | None = None
    agent_np: list[Any] = []

    i = 0
    while i < n:
        tok = tokens[i]
        low = tok.surface.lower()
        role = roles[i]

        # Multi-word prepositional phrases (`dahil sa`, `bangod sa`, `para sa`, `tungkol sa`)
        if tok.is_phrase and low in ("dahil sa", "bangod sa", "tungod sa", "para sa", "tungkol sa"):
            slots["OBL"].append(tok)
            i += 1
            if i < n and not tokens[i].is_punct:
                slots["OBL"].append(tokens[i])
                i += 1
            continue

        # Multi-word Hiligaynon existential `may ara`
        if low == "may" and i + 1 < n and tokens[i + 1].surface.lower() == "ara":
            slots["EXIST"].append(_make_tok(token_cls, "may ara", "there is", pos="phrase"))
            i += 2
            continue
        if low == "wala" and i + 1 < n and tokens[i + 1].surface.lower() in ("sang", "sing"):
            is_exist_neg = True
            slots["EXIST"].append(_make_tok(token_cls, "wala sang", "there is no", pos="phrase"))
            i += 2
            continue
        if low in ("may", "mayroon") and i == 0:
            slots["EXIST"].append(_make_tok(token_cls, low, "there is", pos="phrase"))
            i += 1
            continue
        if low == "walang" and i == 0:
            is_exist_neg = True
            slots["EXIST"].append(_make_tok(token_cls, low, "there is no", pos="phrase"))
            i += 1
            continue

        if role == "WH" and not slots["WH"]:
            slots["WH"].append(tok)
            i += 1
            continue

        if low in _NEG_WORDS and not neg_kind:
            neg_kind = low
            i += 1
            continue

        if low in ENCLITIC_SET and (role == "ENCLITIC" or low in ("na", "pa", "lang", "lamang", "gid", "man", "gihapon", "gali", "pala", "kuno", "daw", "ba", "po", "ho", "anay", "muna")):
            if low in ("ba", "po", "ho"):
                i += 1
                continue
            gloss = map_enclitic(low, "en")
            if gloss:
                etok = _make_tok(token_cls, low, gloss, pos="adverb")
                if low in ("na", "pa", "gid", "talaga", "lang", "lamang", "man", "din", "rin", "gihapon"):
                    slots["ENCL_PRE"].append(etok)
                else:
                    slots["ENCL_POST"].append(etok)
            i += 1
            continue

        if low in ("na", "nga"):
            i += 1
            continue

        if _is_clause_verb(i) and not slots["VERB"]:
            if getattr(tok, "focus_role", "") == "patient" or any(a in ("gin-", "gina-", "<in>", "-in", "-on", "-hon") for a in tok.affixes):
                is_patient_focus = True
            slots["VERB"].append(tok)
            i += 1
            continue

        # Secondary infinitive complement verb after modal/desiderative (`gusto niya magtuon` -> `he likes to study`)
        if _is_clause_verb(i) and slots["VERB"] and slots["VERB"][0].root in ("gusto", "luyag", "kailangan", "kinahanglan", "subok", "tilaw"):
            tok.aspect = "infinitive"
            slots["OBJ"].append(tok)
            i += 1
            continue

        if tok.pos == "adjective" and not slots["VERB"] and not slots["ADJ_PRED"]:
            slots["ADJ_PRED"].append(tok)
            i += 1
            continue

        # Topic / Subject marker (`ang`, `si`)
        if low in ("ang", "si"):
            chunk, next_i = _extract_np_chunk(tokens, i, include_det=(low == "ang"))
            # Force head word inside `ang NP` to noun so `ang obra` renders as `the work`, not a conjugated verb
            for c_tok in chunk:
                if c_tok.pos == "verb":
                    c_tok.pos = "noun"
            if not slots["SUBJ"]:
                slots["SUBJ"].extend(chunk)
            else:
                slots["OBJ"].extend(chunk)
            i = next_i
            continue

        # Object / Genitive marker (`ng`, `sang`, `ni`)
        if low in ("ng", "sang", "sing", "ni"):
            chunk, next_i = _extract_np_chunk(tokens, i, include_det=False)
            for c_tok in chunk:
                if c_tok.pos == "verb":
                    c_tok.pos = "noun"
            if is_patient_focus and not agent_np and agent_pron_tok is None and chunk:
                # Ergative nominal agent in patient-focus clause (`Binasa ng bata ang libro` -> `The child read the book`)
                if low != "ni":
                    agent_np = [_make_tok(token_cls, "the", "the", pos="marker"), *chunk]
                else:
                    agent_np = list(chunk)
            elif slots["ADJ_PRED"] and not slots["VERB"] and slots["SUBJ"]:
                slots["GEN_MOD"].append(_make_tok(token_cls, low, "of", pos="marker"))
                slots["GEN_MOD"].extend(chunk)
            else:
                slots["OBJ"].extend(chunk)
            i = next_i
            continue

        # Oblique / Locative marker (`sa`, `kay`)
        if low in ("sa", "kay"):
            chunk, next_i = _extract_np_chunk(tokens, i, include_det=False)
            prep = _make_tok(token_cls, low, "to" if (slots["VERB"] and slots["VERB"][0].target_lemma in ("go", "walk", "run", "come", "return", "travel")) else "in", pos="marker")
            slots["OBL"].append(prep)
            slots["OBL"].extend(chunk)
            i = next_i
            continue

        # Pronouns (`ako`, `siya`, `ka`, `ko`, `niya`, etc.)
        if low in _ANG_PRONOUNS:
            if not slots["SUBJ"]:
                slots["SUBJ"].append(tok)
            else:
                slots["OBJ"].append(tok)
            i += 1
            continue

        if low in _NG_PRONOUNS:
            if is_patient_focus and agent_pron_tok is None:
                # In patient focus (`Ginbasa niya ang libro`), genitive pronoun is the AGENT (`he/she`)
                nom_map = {"ko": "I", "mo": "you", "niya": "he", "namin": "we", "natin": "we", "namon": "we", "naton": "we", "nila": "they"}
                agent_pron_tok = _make_tok(token_cls, low, nom_map.get(low, tok.target_lemma or "he"), pos="pronoun")
            elif not slots["SUBJ"]:
                nom_map = {"ko": "I", "mo": "you", "niya": "he", "namin": "we", "natin": "we", "namon": "we", "naton": "we", "nila": "they"}
                slots["SUBJ"].append(_make_tok(token_cls, low, nom_map.get(low, tok.target_lemma or "I"), pos="pronoun"))
            else:
                slots["OBJ"].append(tok)
            i += 1
            continue

        if tok.pos == "adverb" or tok.root in ("kahapon", "ngayon", "subong", "bukas", "bwas", "araw-araw", "adlaw-adlaw"):
            slots["ADV"].append(tok)
            i += 1
            continue

        # Bare noun after existential (`May tubig sa mesa`) or object
        if slots["EXIST"] and not slots["OBJ"]:
            slots["OBJ"].append(tok)
        elif not slots["OBJ"]:
            slots["OBJ"].append(tok)
        else:
            slots["ADV"].append(tok)
        i += 1

    # --- Select Permutation Vector from PERMUTATION_MATRIX ---
    # Case 1: Existential (`May tubig sa mesa` / `May libro ako`)
    if slots["EXIST"] and not slots["VERB"]:
        if slots["SUBJ"] and not is_exist_neg:
            slots["EXIST_HAVE"].append(_make_tok(token_cls, "may", "have", pos="verb"))
            order = PERMUTATION_MATRIX["austro_to_en_possess"]
            rule = "P_exist_possess(VSO->SVO)"
        else:
            order = PERMUTATION_MATRIX["austro_to_en_exist"]
            rule = "P_exist(EXIST->EN)"
        out: list[Any] = []
        for sname in order:
            out.extend(slots[sname])
        return out, rule

    # Case 2: Predicate-Adjective clause (`Basa ang damit` -> `The clothes are wet`, `Hindi masaya ang bata` -> `The child is not happy`)
    if slots["ADJ_PRED"] and not slots["VERB"] and slots["SUBJ"]:
        subj_head = slots["SUBJ"][-1].target_lemma.lower()
        cop = "am" if subj_head == "i" else ("are" if subj_head in ("you", "we", "they", "clothes", "earnings", "shoes") else "is")
        slots["COPULA"].append(_make_tok(token_cls, "be", cop, pos="aux"))
        if neg_kind:
            slots["NEG_INLINE"].append(_make_tok(token_cls, neg_kind, "not", pos="adverb"))
        out = []
        for sname in PERMUTATION_MATRIX["austro_to_en_adj"]:
            out.extend(slots[sname])
        return out, "P_pred_adj(VS->SV)"

    # Case 3: Verbal clause (Actor-focus or Patient-focus, with Negation & Interrogative support)
    if slots["VERB"]:
        verb = slots["VERB"][0]
        # Weather verbs without overt subject (`umulan` -> `it rained`) get English dummy subject `it`
        if not slots["SUBJ"] and agent_pron_tok is None and verb.target_lemma.lower() in ("rain",):
            slots["SUBJ"].append(_make_tok(token_cls, "it", "it", pos="pronoun"))
        # Hiligaynon `wala` + verb = past negative (`Wala siya nagkaon` -> `He did not eat`)
        if neg_kind == "wala":
            verb.aspect = "completed_negative"
        elif neg_kind in ("hindi", "indi"):
            if verb.aspect == "completed":
                verb.aspect = "completed_negative"
            elif verb.aspect == "progressive":
                verb.aspect = "progressive_negative"
            elif verb.aspect == "contemplative":
                verb.aspect = "contemplative_negative"
            else:
                verb.aspect = "negative"
        elif neg_kind == "huwag":
            verb.aspect = "imperative_negative"

        # Patient focus (`Ginbasa niya ang libro` -> `He read the book`, `Binasa ng bata ang libro` -> `The child read the book`)
        if is_patient_focus and (agent_pron_tok is not None or agent_np):
            agent_tokens = [agent_pron_tok] if agent_pron_tok is not None else agent_np
            if slots["SUBJ"]:
                slots["OBJ"] = agent_tokens
                order = PERMUTATION_MATRIX["austro_to_en_pat"]
                rule = "P_patient_focus(VOS->SVO)"
            else:
                # Relative clause with elided patient head (`nga ginbakal sang bata` -> `that the child bought`)
                slots["SUBJ"] = agent_tokens
                order = PERMUTATION_MATRIX["austro_to_en_vso"]
                rule = "P_patient_rel(VS->SV)"
        else:
            if agent_pron_tok is not None and not slots["SUBJ"]:
                slots["SUBJ"] = [agent_pron_tok]
            elif agent_np and not slots["SUBJ"]:
                slots["SUBJ"] = agent_np
            order = PERMUTATION_MATRIX["austro_to_en_vso"]
            # Keep original exact Stage 5 rule label `"VSO->SVO"` for simple canonical actor-focus VSO
            if not slots["WH"] and not neg_kind and not slots["ENCL_PRE"] and not slots["ENCL_POST"]:
                rule = "VSO->SVO"
            else:
                rule = "P_matrix(VSO->SVO)"

        # Yes/No question (`ba` or WH-question with verb): insert English auxiliary `did`/`do`/`will` cleanly
        if (has_ba or slots["WH"]) and slots["SUBJ"] and not neg_kind and verb.aspect in ("completed", "base", "contemplative"):
            subj_word = slots["SUBJ"][0].target_lemma.lower()
            if verb.aspect == "completed":
                aux = _make_tok(token_cls, "do", "did", pos="aux")
                verb.aspect = "base"
            elif verb.aspect == "contemplative":
                aux = _make_tok(token_cls, "will", "will", pos="aux")
                verb.aspect = "base"
            else:
                aux = _make_tok(token_cls, "do", "does" if subj_word in ("he", "she") else "do", pos="aux")
            out_q: list[Any] = [*slots["WH"], aux, *slots["SUBJ"], *slots["ENCL_PRE"], verb, *slots["OBJ"], *slots["OBL"], *slots["ADV"], *slots["ENCL_POST"]]
            return out_q, "P_interrogative(VSO->SVO)"

        # WH-question + negative (`Bakit hindi siya pumunta sa paaralan?` -> `Why did he not go to school?`)
        if slots["WH"] and neg_kind and slots["SUBJ"]:
            aux_w = "did" if verb.aspect == "completed_negative" else ("will" if verb.aspect == "contemplative_negative" else "does" if slots["SUBJ"][0].target_lemma.lower() in ("he", "she") else "do")
            verb.aspect = "base"
            out_qn = [
                *slots["WH"],
                _make_tok(token_cls, "aux", aux_w, pos="aux"),
                *slots["SUBJ"],
                _make_tok(token_cls, neg_kind, "not", pos="adverb"),
                *slots["ENCL_PRE"],
                verb,
                *slots["OBJ"],
                *slots["OBL"],
                *slots["ADV"],
                *slots["ENCL_POST"],
            ]
            return out_qn, "P_wh_neg(VSO->SVO)"

        out_v: list[Any] = []
        for sname in order:
            out_v.extend(slots[sname])
        return out_v, rule

    return tokens, "linear"


def _enforce_austronesian_post_head_enclitics(tokens: list[Any], target_lang: str) -> list[Any]:
    """Guarantee post-head enclitic placement in TL/HIL (`mabug-at gid`, NEVER `gid mabug-at`)."""
    enclitic_targets = set(ENCLITIC_SET) | {"pa rin"}
    out: list[Any] = []
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        t_low = (tok.target_lemma or tok.surface).lower()
        # Collect consecutive pre-head enclitics (e.g. English `really heavy` -> `[gid, mabug-at]`)
        if (
            (t_low in enclitic_targets or tok.pos == "enclitic")
            and not tok.is_punct
            and i + 1 < n
        ):
            j = i
            cluster: list[Any] = []
            while j < n:
                cj = tokens[j]
                clow = (cj.target_lemma or cj.surface).lower()
                if (clow in enclitic_targets or cj.pos == "enclitic") and not cj.is_punct:
                    cluster.append(cj)
                    j += 1
                else:
                    break
            if j < n and tokens[j].pos in ("adjective", "verb") and not tokens[j].is_punct:
                head = tokens[j]
                ordered_keys = sort_enclitic_cluster([(c.target_lemma or c.surface).lower() for c in cluster])
                ordered_toks: list[Any] = []
                used: set[int] = set()
                for key in ordered_keys:
                    for c_idx, c in enumerate(cluster):
                        if c_idx not in used and (c.target_lemma or c.surface).lower() == key:
                            ordered_toks.append(c)
                            used.add(c_idx)
                            break
                for c_idx, c in enumerate(cluster):
                    if c_idx not in used:
                        ordered_toks.append(c)
                out.append(head)
                out.extend(ordered_toks)
                i = j + 1
                continue
        out.append(tok)
        i += 1
    return out


def permute_english_to_austronesian(
    tokens: list[Any],
    target_lang: str,
    token_cls: type,
) -> tuple[list[Any], str]:
    """Apply Permutation Matrix `P` from English SVO (auxiliaries, modals, negations, pred-adj, existentials) to TL/HIL VSO."""
    if not tokens:
        return [], "linear"

    # Existential: `there is/was [no] X ...` -> `may / may ara / walang / wala sang X ...`
    if len(tokens) >= 2 and tokens[0].root == "there" and tokens[1].surface.lower() in ("is", "are", "was", "were"):
        rest = tokens[2:]
        if rest and rest[0].root == "no":
            ex_tok = _make_tok(token_cls, "there is no", "walang" if target_lang == "tl" else "wala sang", pos="phrase")
            return _enforce_austronesian_post_head_enclitics([ex_tok, *rest[1:]], target_lang), "P_exist(EN->VSO)"
        ex_tok = _make_tok(token_cls, "there is", "may" if target_lang == "tl" else "may ara", pos="phrase")
        return _enforce_austronesian_post_head_enclitics([ex_tok, *rest], target_lang), "P_exist(EN->VSO)"

    # Detect subject (pronoun OR `the/a + [adj*] + noun [+ __REL_k__]`)
    subj_end = 0
    if tokens[0].root in {"i", "you", "he", "she", "we", "they", "it"}:
        subj_end = 1
        if subj_end < len(tokens) and tokens[subj_end].surface.startswith("__REL_"):
            subj_end += 1
    elif tokens[0].root in ("the", "a", "my", "your", "our", "his", "her", "their") and len(tokens) >= 2:
        j = 1
        while j < len(tokens) and tokens[j].pos == "adjective":
            j += 1
        if j < len(tokens) and tokens[j].pos == "noun":
            subj_end = j + 1
            if subj_end < len(tokens) and tokens[subj_end].surface.startswith("__REL_"):
                subj_end += 1

    # Also handle subject-less English relative clauses (`who walked to market`, `that was really heavy`)
    if subj_end == 0:
        if tokens[0].pos in ("aux", "modal", "verb", "adverb", "enclitic", "adjective"):
            subj: list[Any] = []
            rest = list(tokens)
        else:
            return _enforce_austronesian_post_head_enclitics(tokens, target_lang), "linear"
    else:
        subj = tokens[:subj_end]
        rest = tokens[subj_end:]

    # Parse English auxiliaries, modals (`was`, `were`, `is`, `are`, `kept`, `could`, `would`, `should`, `can`), and `not`
    is_neg = False
    aux_aspect = ""
    modal_toks: list[Any] = []
    pre_enclitics: list[Any] = []

    while rest and rest[0].pos in ("aux", "modal"):
        aux_r = rest[0].root.lower()
        if aux_r == "did":
            aux_aspect = "completed"
        elif aux_r in ("was", "were"):
            aux_aspect = "completed"
        elif aux_r in ("will", "shall", "would"):
            aux_aspect = "contemplative"
        elif aux_r in ("am", "is", "are"):
            aux_aspect = "progressive"
        elif aux_r == "kept":
            aux_aspect = "progressive"
            modal_toks.append(_make_tok(token_cls, "kept", "patuloy na" if target_lang == "tl" else "padayon nga", pos="adverb"))
        elif aux_r == "should":
            aux_aspect = "contemplative"
            modal_toks.append(_make_tok(token_cls, "should", "dapat", pos="adverb"))
        elif aux_r in ("can", "could"):
            aux_aspect = "contemplative"
            modal_toks.append(_make_tok(token_cls, aux_r, "pwede" if target_lang == "hil" else "maaari", pos="adverb"))
        rest = rest[1:]
        if rest and rest[0].root == "not":
            is_neg = True
            rest = rest[1:]

    if rest and rest[0].root == "not":
        is_neg = True
        rest = rest[1:]

    # Collect pre-predicate enclitics / intensifiers (`really`, `very`, `already`, `still`, `only`)
    while rest and (rest[0].pos == "enclitic" or (rest[0].target_lemma or "").lower() in ENCLITIC_SET):
        pre_enclitics.append(rest[0])
        rest = rest[1:]

    if not rest:
        return _enforce_austronesian_post_head_enclitics(tokens, target_lang), "linear"

    # Case A: Predicate-Adjective clause (`The bag is really heavy` -> `Mabug-at gid ang bag`, `The road was wet` -> `Basa ang dalan`)
    if rest[0].pos == "adjective":
        pred_adj = rest[0]
        tail = rest[1:]
        reordered_adj: list[Any] = []
        if is_neg:
            neg_w = "hindi" if target_lang == "tl" else "indi"
            reordered_adj.append(_make_tok(token_cls, "not", neg_w, pos="adverb"))
        reordered_adj.extend(modal_toks)
        reordered_adj.append(pred_adj)
        # Post-head enclitics right after predicate adjective (`mabug-at gid`, never `gid mabug-at`)
        reordered_adj.extend(pre_enclitics)
        reordered_adj.extend(subj)
        reordered_adj.extend(tail)
        return _enforce_austronesian_post_head_enclitics(reordered_adj, target_lang), "P_pred_adj(SV->VS)"

    if rest[0].pos != "verb":
        return _enforce_austronesian_post_head_enclitics([*modal_toks, *rest, *pre_enclitics, *subj], target_lang), "linear"

    verb = rest[0]
    obj = rest[1:]
    if aux_aspect:
        # Keep `-ing` progressive for `was/were/kept + V-ing`, otherwise apply auxiliary aspect
        if verb.aspect == "base" or (aux_aspect == "contemplative" and modal_toks):
            verb.aspect = aux_aspect

    marker_word = "ng" if target_lang == "tl" else "sang"
    reordered: list[Any] = []
    if is_neg:
        if target_lang == "hil" and verb.aspect == "completed" and not modal_toks:
            neg_w = "wala"
        else:
            neg_w = "hindi" if target_lang == "tl" else "indi"
        reordered.append(_make_tok(token_cls, "not", neg_w, pos="adverb"))
        if modal_toks:
            reordered.extend(modal_toks)
        # Clitic pronoun fronts before verb in negation (`Hindi ako kumain ng kanin`)
        if len(subj) == 1 and subj[0].pos == "pronoun":
            reordered.extend(subj)
            reordered.extend(pre_enclitics)
            reordered.append(verb)
        else:
            reordered.append(verb)
            reordered.extend(pre_enclitics)
            reordered.extend(subj)
    else:
        if modal_toks:
            reordered.extend(modal_toks)
        reordered.append(verb)
        reordered.extend(pre_enclitics)
        reordered.extend(subj)

    if obj:
        if obj[0].pos != "marker" and obj[0].root not in ("to", "in", "at", "from", "with", "for"):
            reordered.append(_make_tok(token_cls, marker_word, marker_word, pos="marker"))
        reordered.extend(obj)

    return _enforce_austronesian_post_head_enclitics(reordered, target_lang), "SVO->VSO"


def transfer_direct_tl_hil(
    tokens: list[Any],
    source_lang: str,
    target_lang: str,
) -> tuple[list[Any], str]:
    """Direct `tl <-> hil` morphological & enclitic transfer without English pivot loss."""
    out: list[Any] = []
    enclitic_buf: list[Any] = []

    def _flush_enclitics() -> None:
        if not enclitic_buf:
            return
        ordered_keys = sort_enclitic_cluster([e.surface.lower() for e in enclitic_buf])
        for key in ordered_keys:
            mapped = map_enclitic(key, target_lang)
            if mapped:
                match_tok = next(e for e in enclitic_buf if e.surface.lower() == key)
                match_tok.target_lemma = mapped
                out.append(match_tok)
        enclitic_buf.clear()

    for idx, tok in enumerate(tokens):
        low = tok.surface.lower()
        next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else None
        prev_tok = tokens[idx - 1] if idx > 0 else None

        # Distinguish Tagalog aspectual enclitic `na` ("already") from linker `na` ("that"/modifier)
        is_enclitic_na = (
            low == "na"
            and (
                (next_tok is not None and (next_tok.surface.lower() in ENCLITIC_SET or next_tok.surface.lower() in _ANG_PRONOUNS or next_tok.pos == "pronoun"))
                or (prev_tok is not None and prev_tok.pos in ("verb", "adjective") and (next_tok is None or next_tok.pos not in ("noun", "adjective")))
            )
        )
        if is_enclitic_na:
            tok.pos = "enclitic"
            enclitic_buf.append(tok)
            continue

        if low in ENCLITIC_SET and tok.pos in ("enclitic", "adverb", "unknown", "marker") and low != "na":
            enclitic_buf.append(tok)
            continue

        _flush_enclitics()

        # Direct case marker & linker alignment
        if source_lang == "tl" and target_lang == "hil":
            if low == "ng":
                tok.target_lemma = "sang"
            elif low == "hindi":
                tok.target_lemma = "indi"
            elif low == "walang":
                tok.target_lemma = "wala sang"
            elif low == "mayroon":
                tok.target_lemma = "may ara"
            elif low == "na":
                tok.target_lemma = "nga"
        elif source_lang == "hil" and target_lang == "tl":
            if low in ("sang", "sing"):
                tok.target_lemma = "ng"
            elif low == "indi":
                tok.target_lemma = "hindi"
            elif low == "nga":
                tok.target_lemma = "na"
        out.append(tok)

    _flush_enclitics()
    return _enforce_austronesian_post_head_enclitics(out, target_lang), "VSO->VSO"

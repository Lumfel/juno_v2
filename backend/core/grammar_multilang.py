"""Deterministic 0-AI Multilingual Grammar & Orthography Checkers (`tl`, `hil`, `es`, `fr`, `ja`).

100% offline, zero LLM calls, zero external dependencies.
Each checker returns `MultilangHit` spans in Python code-point indices, which `GrammarEngine`
converts to UTF-16 offsets, inline diffs, and categorized findings cleanly.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

MultilangCode = Literal["tl", "hil", "es", "fr", "ja"]
MULTILANG_CODES: tuple[str, ...] = ("tl", "hil", "es", "fr", "ja")


@dataclass(frozen=True)
class MultilangHit:
    category: Literal["spelling", "grammar", "style", "dialect"]
    rule_id: str
    message: str
    start: int
    end: int
    replacements: tuple[str, ...]
    severity: Literal["error", "warning", "info"] = "error"
    card_title: str = "Fix grammar"


def _match_case(src: str, dst: str) -> str:
    if not src or not dst:
        return dst
    if src.isupper() and len(src) > 1:
        return dst.upper()
    if src[0].isupper():
        return dst[0].upper() + dst[1:]
    return dst.lower()


# ======================================================================
# 1. TAGALOG / FILIPINO (`tl`)
# ======================================================================
_TL_MANNER_ADVERBS = {
    "mabilis", "mabagal", "maayos", "mabuti", "masaya", "malakas", "mahina",
    "tahimik", "husto", "lubos", "sobra", "totoo", "wasto", "maingat", "madali",
    "mahirap", "tuluyan", "todo", "bigla", "malinaw", "matagal", "maaga", "huli",
    "malalim", "mataas", "mababa", "tama", "mali", "diretso", "mahinahon",
}
_TL_OBJECT_NOUNS_AFTER_NANG = {
    "kanin", "tubig", "pagkain", "libro", "aklat", "bahay", "damit", "pera",
    "kape", "gatas", "tinapay", "ulam", "prutas", "gulay", "kotse", "telepono",
    "sulat", "mensahe", "trabaho", "proyekto", "tulong", "kaibigan", "guro",
    "estudyante", "bata", "aso", "pusa", "bulaklak", "musika", "pelikula",
}
_TL_CLAUSE_START_VERBS = {
    "dumating", "umalis", "makita", "matapos", "magising", "matulog", "umuwi",
    "magsimula", "huminto", "pumasok", "lumabas", "umulan", "sumikat", "lumubog",
}
_TL_MAYROON_FOLLOWERS = {
    "ako", "ikaw", "ka", "siya", "kami", "tayo", "kayo", "sila",
    "ba", "pa", "na", "din", "rin", "daw", "raw", "nga", "yata", "pala", "man", "naman",
}
_TL_MAYROON_BARE_NOUNS = {
    "bahay", "pagkain", "tubig", "pera", "libro", "trabaho", "oras", "panahon",
    "problema", "tanong", "sagot", "kaibigan", "anak", "klase", "pulong", "plano",
    "proyekto", "ideya", "buhay", "puso", "gamit", "sasakyan", "aso", "pusa",
}
_TL_KONG_BEFORE_NOUNS = {
    "gusto", "nais", "ibig", "mahal", "kaibigan", "nanay", "tatay", "ina", "ama",
    "anak", "kapatid", "bahay", "libro", "trabaho", "plano", "sabihin", "malaman",
    "gawin", "puntahan", "makita", "kainin", "bilhin", "basahin", "isulat",
}
_TL_KUNG_TRIGGERS = {
    "pupunta", "pumunta", "gusto", "puwede", "pwede", "maaari", "sakali", "may",
    "mayroon", "wala", "hindi", "oo", "totoo", "kailangan", "uulan", "aalis",
    "darating", "matapos", "paano", "saan", "kailan", "sino", "ano", "bakit", "ikaw", "siya", "ka",
}
_TL_VOWEL_END_MODIFIERS = {
    "maganda", "malaki", "mabuti", "masaya", "bago", "luma", "puti", "pula",
    "mahaba", "maikli", "mataas", "mababa", "matanda", "bata", "isa", "dalawa",
    "tatlo", "lima", "marami", "kaunti", "totoo", "buo", "sariwa", "simple",
    "libre", "puno", "mahina", "malaya", "banayad", "maaga",
}
_TL_LINKER_NOUN_STOP = {
    "ako", "ikaw", "ka", "siya", "kami", "tayo", "kayo", "sila", "rin", "din",
    "raw", "daw", "ba", "pa", "po", "naman", "lang", "lamang", "pala", "nga",
    "dito", "diyan", "doon", "ngayon", "bukas", "kahapon", "sa", "ng", "ang",
}
_TL_REDUPLICATIONS: dict[str, str] = {
    "araw araw": "araw-araw",
    "gabi gabi": "gabi-gabi",
    "isa isa": "isa-isa",
    "unti unti": "unti-unti",
    "sari sari": "sari-sari",
    "halo halo": "halo-halo",
    "basta basta": "basta-basta",
    "sama sama": "sama-sama",
    "sabay sabay": "sabay-sabay",
    "paulit ulit": "paulit-ulit",
    "iba iba": "iba-iba",
    "taon taon": "taon-taon",
    "buwan buwan": "buwan-buwan",
    "linggo linggo": "linggo-linggo",
    "oras oras": "oras-oras",
    "minuto minuto": "minuto-minuto",
    "dahan dahan": "dahan-dahan",
}
_TL_PREFIX_GLOTTAL_HYPHENS: dict[str, str] = {
    "nagaaral": "nag-aaral",
    "magaaral": "mag-aaral",
    "nagiisip": "nag-iisip",
    "magiisip": "mag-iisip",
    "pagibig": "pag-ibig",
    "pagasa": "pag-asa",
    "paguwi": "pag-uwi",
    "pagalis": "pag-alis",
    "naginom": "nag-inom",
    "maginom": "mag-inom",
    "paguusap": "pag-uusap",
    "naguusap": "nag-uusap",
}


def check_tagalog(src: str) -> list[MultilangHit]:
    hits: list[MultilangHit] = []

    # 1. `ng` vs `nang`
    # 1a. Repeated verbs joined by `ng` -> `nang` ("kain ng kain" -> "kain nang kain")
    for m in re.finditer(r"\b([A-Za-z]{3,})\s+(ng)\s+\1\b", src, re.IGNORECASE):
        fixed = f"{m.group(1)} {_match_case(m.group(2), 'nang')} {m.group(1)}"
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="tl_ng_nang_repeat",
                message="Use 'nang' between repeated verbs in Tagalog.",
                start=m.start(),
                end=m.end(),
                replacements=(fixed,),
            )
        )

    # 1b. `ng` before manner adverbs -> `nang` ("tumakbo ng mabilis" -> "tumakbo nang mabilis")
    for m in re.finditer(r"\b(ng)\s+([A-Za-z]+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _TL_MANNER_ADVERBS:
            repl = _match_case(m.group(1), "nang")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_ng_nang_adverb",
                    message=f"Use 'nang' before adverb of manner '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )

    # 1c. Sentence-initial `Ng <verb>` -> `Nang` ("Ng dumating siya..." -> "Nang dumating siya...")
    for m in re.finditer(r"(?:^|[.!?]\s+|\n)([Nn]g)\s+([A-Za-z]+)\b", src):
        if m.group(2).lower() in _TL_CLAUSE_START_VERBS:
            repl = _match_case(m.group(1), "nang")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_ng_nang_time_clause",
                    message="Use 'Nang' to introduce a temporal ('when') clause.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )

    # 1d. `nang` before direct object/possessed noun -> `ng` ("kumain nang kanin" -> "kumain ng kanin")
    for m in re.finditer(r"\b(nang)\s+([A-Za-z]+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _TL_OBJECT_NOUNS_AFTER_NANG:
            repl = _match_case(m.group(1), "ng")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_nang_ng_object",
                    message=f"Use 'ng' before the object/noun '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )

    # 2. `din`/`daw` vs `rin`/`raw`
    for m in re.finditer(r"\b([A-Za-zÀ-ÿ'-]+)\s+(din|daw|rin|raw)\b", src, re.IGNORECASE):
        prev = m.group(1).lower()
        part = m.group(2)
        part_low = part.lower()
        ends_vowel_or_wy = prev[-1:] in "aeiouwy"
        # KWF exception: keep `din`/`daw` if the final syllable already has `r` (e.g. `araw din`, `maaari din`, `pari din`)
        tail_has_r = "r" in prev[-3:]
        if ends_vowel_or_wy and not tail_has_r and part_low in ("din", "daw"):
            want = "rin" if part_low == "din" else "raw"
            repl = _match_case(part, want)
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_din_rin",
                    message=f"After vowel/w/y ending '{m.group(1)}', use '{repl}' instead of '{part}'.",
                    start=m.start(2),
                    end=m.end(2),
                    replacements=(repl,),
                )
            )
        elif (not ends_vowel_or_wy) and part_low in ("rin", "raw"):
            want = "din" if part_low == "rin" else "daw"
            repl = _match_case(part, want)
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_rin_din",
                    message=f"After consonant ending '{m.group(1)}', use '{repl}' instead of '{part}'.",
                    start=m.start(2),
                    end=m.end(2),
                    replacements=(repl,),
                )
            )

    # 3. `may` vs `mayroon`
    for m in re.finditer(r"\b(may)\s+([A-Za-z]+)\b", src, re.IGNORECASE):
        nxt = m.group(2).lower()
        if nxt in _TL_MAYROON_FOLLOWERS:
            repl = _match_case(m.group(1), "mayroon")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_may_mayroon",
                    message=f"Use 'mayroon' before pronoun/enclitic '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )
    for m in re.finditer(r"\b(may)(?=\s*[.!?]|$)", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "mayroon")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="tl_may_clause_end",
                message="Use 'mayroon' (not 'may') at the end of a clause or sentence.",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b(mayroon)\s+([A-Za-z]+)\b", src, re.IGNORECASE):
        nxt = m.group(2).lower()
        if nxt in _TL_MAYROON_BARE_NOUNS:
            repl_may = _match_case(m.group(1), "may") + " " + m.group(2)
            repl_ng = _match_case(m.group(1), "mayroong") + " " + m.group(2)
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_mayroon_linker",
                    message=f"Use 'may {m.group(2)}' or 'mayroong {m.group(2)}' before a noun.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl_may, repl_ng),
                )
            )

    # 4. `kung` vs `kong`
    for m in re.finditer(r"(?:^|[.!?]\s+|,\s+|\n)(kong)\s+([A-Za-z]+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _TL_KUNG_TRIGGERS:
            repl = _match_case(m.group(1), "kung")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_kong_kung",
                    message="Use conditional conjunction 'kung' ('if/whether') instead of 'kong'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )
    for m in re.finditer(r"\b([A-Za-z]+)\s+(kung)\s+([A-Za-z]+)\b", src, re.IGNORECASE):
        if m.group(1).lower() in _TL_KONG_BEFORE_NOUNS:
            repl = _match_case(m.group(2), "kong")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_kung_kong",
                    message="Use 'kong' ('ko + -ng') for first-person linker instead of conditional 'kung'.",
                    start=m.start(2),
                    end=m.end(2),
                    replacements=(repl,),
                )
            )

    # 5. `-ng` vs `na` linker after vowel-ending modifiers
    for m in re.finditer(r"\b([A-Za-z]+)\s+na\s+([A-Za-z]+)\b", src, re.IGNORECASE):
        adj = m.group(1)
        noun = m.group(2)
        if adj.lower() in _TL_VOWEL_END_MODIFIERS and noun.lower() not in _TL_LINKER_NOUN_STOP:
            repl = f"{adj}ng {noun}"
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="tl_linker_ng",
                    message=f"Attach '-ng' directly to vowel-ending '{adj}' ('{adj}ng {noun}').",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                )
            )

    # 6. Hyphenated reduplication & consonant-vowel prefix hyphens
    for unhyph, hyph in _TL_REDUPLICATIONS.items():
        for m in re.finditer(rf"\b{re.escape(unhyph)}\b", src, re.IGNORECASE):
            repl = _match_case(m.group(0), hyph)
            hits.append(
                MultilangHit(
                    category="spelling",
                    rule_id="tl_reduplication_hyphen",
                    message=f"Hyphenate full reduplication '{repl}'.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                    card_title="Correct spelling",
                )
            )
    for unhyph, hyph in _TL_PREFIX_GLOTTAL_HYPHENS.items():
        for m in re.finditer(rf"\b{re.escape(unhyph)}\b", src, re.IGNORECASE):
            repl = _match_case(m.group(0), hyph)
            hits.append(
                MultilangHit(
                    category="spelling",
                    rule_id="tl_prefix_hyphen",
                    message=f"Insert a hyphen between consonant prefix and vowel root: '{repl}'.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                    card_title="Correct spelling",
                )
            )

    return hits


# ======================================================================
# 2. HILIGAYNON (`hil`)
# ======================================================================
_HIL_INDI_TRIGGERS = {
    "pwede", "puwede", "gusto", "luyag", "mahimo", "magakaon", "makaon",
    "makadto", "magkadto", "maglakat", "malakat", "magtulog", "matulog",
    "maghambal", "magtuon", "magtrabaho", "maayo", "nami", "matuod",
}
_HIL_WALA_TRIGGERS = {
    "sang", "nagkaon", "nagkadto", "naglakat", "nagpuli", "nagbakal",
    "naghambal", "nagtuon", "nagtrabaho", "ginkaon", "ginhimo", "ginhatag",
    "ginbakal", "ginkuha", "gindala", "ginbasa", "ginsulat", "nakita", "nabatian",
}
_HIL_OBJECT_NOUNS = {
    "kan-on", "tubig", "pagkaon", "libro", "kape", "bulak", "isda", "karne",
    "prutas", "utan", "bayo", "kwarta", "balay", "papel", "lapis",
}
_HIL_LOCATIONS = {
    "balay", "eskwelahan", "merkado", "simbahan", "opisina", "banwa",
    "syudad", "siyudad", "iloilo", "bacolod", "ospital", "parke", "baybay", "bukid",
}
_HIL_GID_HEADS = {
    "matahum", "maayo", "namit", "dako", "gamay", "nami", "kanami", "mabudlay",
    "madamo", "mainit", "matugnaw", "malipayon", "subo", "masubo", "mahapos",
    "madasig", "mahinay", "mataas", "manubo", "mabug-at", "matam-is", "kabudlay",
    "kalipay", "tama", "damo", "baskog", "guwapa", "gwapa", "gwapo",
}
_HIL_GLOTTAL_HYPHENS: dict[str, str] = {
    "gabi": "gab-i",
    "kagabi": "kagab-i",
    "mabugat": "mabug-at",
    "bugat": "bug-at",
    "kanon": "kan-on",
    "matamis": "matam-is",
    "tamis": "tam-is",
    "bugos": "bug-os",
    "magan": "mag-an",
    "bulon": "bul-on",
    "sulob": "sul-ob",
    "bagon": "bag-on",
}


def check_hiligaynon(src: str) -> list[MultilangHit]:
    hits: list[MultilangHit] = []

    # 1. `wala` vs `indi`
    for m in re.finditer(r"\b(wala)\s+([A-Za-z-]+)\b", src, re.IGNORECASE):
        nxt = m.group(2).lower()
        if nxt in _HIL_INDI_TRIGGERS or nxt.startswith(("maga", "mag")):
            repl = _match_case(m.group(1), "indi")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="hil_wala_indi",
                    message=f"Use 'indi' (not 'wala') before contemplated/future/modal '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )
    for m in re.finditer(r"\b(indi)\s+([A-Za-z-]+)\b", src, re.IGNORECASE):
        nxt = m.group(2).lower()
        if nxt in _HIL_WALA_TRIGGERS or nxt.startswith(("nag", "gin")):
            repl = _match_case(m.group(1), "wala")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="hil_indi_wala",
                    message=f"Use 'wala' (not 'indi') for past/completed or existential '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )

    # 2. `ang` / `sang` / `sa` case markers
    # 2a. Doubled or conflicting case markers
    for m in re.finditer(r"\b(ang|sang|sa)\s+(ang|sang|sa)\b", src, re.IGNORECASE):
        first = m.group(1)
        second = m.group(2)
        suggs = [first] if first.lower() == second.lower() else [second, first]
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="hil_marker_clash",
                message=f"Duplicate or conflicting case markers '{m.group(0)}' — keep only one.",
                start=m.start(),
                end=m.end(),
                replacements=tuple(suggs),
            )
        )
    # 2b. `sa` instead of `sang` before direct indefinite object after actor verb
    for m in re.finditer(
        r"\b(nagakaon|nagkaon|makaon|nagbakal|nagabakal|naginom|naga-inom|nagbasa|nagsulat)\s+(?:ako|ikaw|ka|siya|kami|kita|kamo|sila)?\s*(sa)\s+([A-Za-z-]+)\b",
        src,
        re.IGNORECASE,
    ):
        if m.group(3).lower() in _HIL_OBJECT_NOUNS:
            repl = _match_case(m.group(2), "sang")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="hil_sa_to_sang",
                    message=f"Use object marker 'sang' before '{m.group(3)}'.",
                    start=m.start(2),
                    end=m.end(2),
                    replacements=(repl,),
                )
            )
    # 2c. `sang` instead of `sa` before location after motion/location verb
    for m in re.finditer(
        r"\b(nagkadto|makadto|nagakadto|nagpuli|mapuli|nagaistar|ara|yara)\s+(?:ako|ikaw|ka|siya|kami|kita|kamo|sila)?\s*(sang)\s+([A-Za-z-]+)\b",
        src,
        re.IGNORECASE,
    ):
        if m.group(3).lower() in _HIL_LOCATIONS:
            repl = _match_case(m.group(2), "sa")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="hil_sang_to_sa",
                    message=f"Use directional/locative marker 'sa' before location '{m.group(3)}'.",
                    start=m.start(2),
                    end=m.end(2),
                    replacements=(repl,),
                )
            )
    # 2d. Tagalog `ng` slipped into Hiligaynon -> `sang`
    for m in re.finditer(r"\b(ng)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "sang")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="hil_ng_to_sang",
                message="In Hiligaynon, use 'sang' instead of Tagalog 'ng'.",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
            )
        )

    # 3. Post-head `gid` (intensifier must follow the head word)
    for m in re.finditer(r"\b(gid)\s+([A-Za-z-]+)\b", src, re.IGNORECASE):
        head = m.group(2)
        if head.lower() in _HIL_GID_HEADS:
            reordered = f"{_match_case(m.group(1), head)} gid"
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="hil_post_head_gid",
                    message=f"'gid' is a post-head intensifier in Hiligaynon — write '{reordered}'.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(reordered,),
                )
            )

    # 4. `kon` vs `kung`
    for m in re.finditer(r"\b(kung)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "kon")
        hits.append(
            MultilangHit(
                category="spelling",
                rule_id="hil_kon_kung",
                message="Standard Hiligaynon uses 'kon' instead of 'kung'.",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
                card_title="Correct spelling",
            )
        )

    # 5. Glottal hyphens (`gab-i`, `mabug-at`, `kan-on`, etc.)
    for unhyph, hyph in _HIL_GLOTTAL_HYPHENS.items():
        for m in re.finditer(rf"\b{re.escape(unhyph)}\b", src, re.IGNORECASE):
            repl = _match_case(m.group(0), hyph)
            hits.append(
                MultilangHit(
                    category="spelling",
                    rule_id="hil_glottal_hyphen",
                    message=f"Mark the Hiligaynon glottal stop with a hyphen: '{repl}'.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                    card_title="Correct spelling",
                )
            )

    return hits


# ======================================================================
# 3. SPANISH (`es`)
# ======================================================================
_ES_MASC_A_EXCEPTIONS = {
    "problema", "tema", "sistema", "programa", "idioma", "día", "dia", "mapa",
    "planeta", "poema", "clima", "agua", "alma", "águila", "aguila", "área", "area",
    "arte", "hambre", "drama", "dilema", "diploma", "esquema", "fantasma", "sofá", "sofa",
}
_ES_FEM_O_EXCEPTIONS = {"mano", "foto", "moto", "radio", "libido"}
_ES_COMMON_FEM_NOUNS = {
    "casa", "mesa", "silla", "puerta", "ventana", "escuela", "ciudad", "noche",
    "tarde", "mañana", "calle", "persona", "familia", "vida", "idea", "historia",
    "música", "comida", "fruta", "flor", "carta", "página", "palabra", "luz", "voz", "paz",
}
_ES_COMMON_MASC_NOUNS = {
    "libro", "perro", "gato", "niño", "hombre", "tiempo", "año", "mundo",
    "trabajo", "proyecto", "carro", "coche", "tren", "barco", "árbol", "jardín",
    "país", "pueblo", "camino", "papel", "color", "amor", "sol", "mar", "pan",
}
_ES_2SG_VERBS = {
    "eres", "tienes", "puedes", "quieres", "sabes", "vas", "estás", "estas",
    "hablas", "comes", "vives", "trabajas", "estudias", "dices", "haces", "ves", "das",
}
_ES_3SG_VERBS = {
    "es", "está", "tiene", "puede", "quiere", "sabe", "va", "dijo", "hizo", "fue",
    "habla", "come", "vive", "trabaja", "estudia", "dice", "hace", "ve", "viene",
}
_ES_MAS_FOLLOWERS = {
    "grande", "pequeño", "pequeña", "alto", "alta", "bajo", "baja", "rápido", "rapido",
    "lento", "fácil", "facil", "difícil", "dificil", "importante", "tarde", "temprano",
    "bien", "mal", "que", "o", "allá", "alla", "cerca", "lejos", "fuerte", "claro",
}
_ES_ESTA_STATE_FOLLOWERS = {
    "aquí", "aqui", "allí", "alli", "ahí", "ahi", "bien", "mal", "listo", "lista",
    "abierto", "abierta", "cerrado", "cerrada", "en", "muy", "siempre", "cerca", "lejos",
}
_ES_QUESTION_ACCENTS = {
    "que": "qué",
    "como": "cómo",
    "donde": "dónde",
    "cuando": "cuándo",
    "quien": "quién",
    "quienes": "quiénes",
    "cual": "cuál",
    "cuanto": "cuánto",
    "cuanta": "cuánta",
}


def _es_noun_gender_number(word_low: str) -> tuple[str | None, str | None]:
    """Return `(gender 'm'|'f'|None, number 'sg'|'pl'|None)` for unambiguous Spanish nouns."""
    if word_low in _ES_MASC_A_EXCEPTIONS:
        return "m", "sg"
    if word_low in _ES_FEM_O_EXCEPTIONS:
        return "f", "sg"
    if word_low in _ES_COMMON_FEM_NOUNS:
        return "f", "sg"
    if word_low in _ES_COMMON_MASC_NOUNS:
        return "m", "sg"
    if word_low.endswith("as") and len(word_low) > 4:
        base = word_low[:-1]
        if base in _ES_MASC_A_EXCEPTIONS:
            return "m", "pl"
        return "f", "pl"
    if word_low.endswith("os") and len(word_low) > 4:
        base = word_low[:-1]
        if base in _ES_FEM_O_EXCEPTIONS:
            return "f", "pl"
        return "m", "pl"
    if word_low.endswith(("ción", "sión", "dad", "tad")) and len(word_low) > 4:
        return "f", "sg"
    if word_low.endswith(("ciones", "siones", "dades", "tades")) and len(word_low) > 6:
        return "f", "pl"
    if word_low.endswith("a") and len(word_low) > 3 and not word_low.endswith(("ista", "ema", "oma")):
        return "f", "sg"
    if word_low.endswith("o") and len(word_low) > 3:
        return "m", "sg"
    return None, None


def check_spanish(src: str) -> list[MultilangHit]:
    hits: list[MultilangHit] = []

    # 1. `a el` -> `al`, `de el` -> `del` (strictly lowercase `el`, skipping proper nouns like `a El Salvador`)
    for m in re.finditer(r"\b([Aa])\s+(el)\b", src):
        repl = _match_case(m.group(1), "al")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="es_contraction_al",
                message="Contract 'a el' to 'al' in Spanish.",
                start=m.start(),
                end=m.end(),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b([Dd]e)\s+(el)\b", src):
        repl = _match_case(m.group(1), "del")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="es_contraction_del",
                message="Contract 'de el' to 'del' in Spanish.",
                start=m.start(),
                end=m.end(),
                replacements=(repl,),
            )
        )

    # 2. Article-noun gender/number agreement
    art_spec = {
        "el": ("def", "m", "sg"),
        "la": ("def", "f", "sg"),
        "los": ("def", "m", "pl"),
        "las": ("def", "f", "pl"),
        "un": ("indef", "m", "sg"),
        "una": ("indef", "f", "sg"),
        "unos": ("indef", "m", "pl"),
        "unas": ("indef", "f", "pl"),
    }
    art_lookup = {v: k for k, v in art_spec.items()}
    for m in re.finditer(r"\b(el|la|los|las|un|una|unos|unas)\s+([a-záéíóúñü]{3,})\b", src, re.IGNORECASE):
        art = m.group(1)
        noun = m.group(2)
        n_low = noun.lower()
        # Skip when `el` is followed by a verb (handled by accent pair `él`) or `la`/`los`/`las` are object pronouns before verbs
        if n_low in _ES_3SG_VERBS or n_low in _ES_2SG_VERBS or n_low in ("que", "cual", "cuales", "mismo", "misma", "más", "mas", "muy", "otro", "otra"):
            continue
        ng, nn = _es_noun_gender_number(n_low)
        if ng is None or nn is None:
            continue
        kind, ag, an = art_spec[art.lower()]
        # Skip `el agua`, `el alma`, `el águila`, `el área`, `el hambre` (already mapped as 'm' above)
        if ag != ng or an != nn:
            want_art = _match_case(art, art_lookup[(kind, ng, nn)])
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="es_article_agreement",
                    message=f"Article–noun agreement: '{noun}' takes '{want_art}'.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(f"{want_art} {noun}",),
                )
            )

    # 3. `hay` / `ahí` / `ay`
    for m in re.finditer(r"\b(ahí|ahi|ay)\s+(un|una|unos|unas|mucho|mucha|muchos|muchas|poco|pocos|que|algo|alguien|nada|nadie|varios|varias)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "hay")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="es_hay_ahi_ay",
                message="Use existential verb 'hay' ('there is/are') here instead of 'ahí'/'ay'.",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b(por|de|desde|hasta|está|esta|estoy|están|estan)\s+(hay)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(2), "ahí")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="es_hay_to_ahi",
                message="Use location adverb 'ahí' ('there') instead of verb 'hay'.",
                start=m.start(2),
                end=m.end(2),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"¡\s*(hay)\s*!", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "ay")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="es_hay_to_ay",
                message="Use interjection '¡Ay!' instead of '¡Hay!'.",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
            )
        )

    # 4. Opening inverted punctuation `¿?` and `¡!`
    cur = 0
    for m in re.finditer(r"[^.!?\n]+[.!?]?", src):
        seg = m.group(0)
        s_start = m.start()
        trimmed = seg.strip()
        if not trimmed:
            continue
        lead_ws = len(seg) - len(seg.lstrip())
        t_start = s_start + lead_ws
        t_end = t_start + len(trimmed)
        if trimmed.endswith("?") and "¿" not in trimmed:
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="es_missing_open_question",
                    message="Spanish questions require an opening inverted question mark '¿'.",
                    start=t_start,
                    end=t_end,
                    replacements=("¿" + trimmed,),
                )
            )
        elif trimmed.endswith("!") and "¡" not in trimmed:
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="es_missing_open_exclaim",
                    message="Spanish exclamations require an opening inverted exclamation mark '¡'.",
                    start=t_start,
                    end=t_end,
                    replacements=("¡" + trimmed,),
                )
            )
        cur = m.end()
    _ = cur

    # 5. Accent minimal pairs (`sí/si`, `más/mas`, `tú/tu`, `él/el`, `está/esta`, `¿qué/cómo/dónde...?`)
    for m in re.finditer(r"(?:^|[.!?]\s+|¡\s*)(si)(?=,|\s*!)", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "sí")
        hits.append(
            MultilangHit(
                category="spelling",
                rule_id="es_accent_si",
                message="Affirmative 'sí' requires an accent mark (tilde).",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
                card_title="Correct spelling",
            )
        )
    for m in re.finditer(r"\b(mas)\s+([a-záéíóúñü]+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _ES_MAS_FOLLOWERS:
            repl = _match_case(m.group(1), "más")
            hits.append(
                MultilangHit(
                    category="spelling",
                    rule_id="es_accent_mas",
                    message="Adverb of quantity 'más' ('more') requires an accent mark.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                    card_title="Correct spelling",
                )
            )
    for m in re.finditer(r"\b(tu)\s+([a-záéíóúñü]+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _ES_2SG_VERBS:
            repl = _match_case(m.group(1), "tú")
            hits.append(
                MultilangHit(
                    category="spelling",
                    rule_id="es_accent_tu",
                    message="Subject pronoun 'tú' ('you') requires an accent mark.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                    card_title="Correct spelling",
                )
            )
    for m in re.finditer(r"\b(el)\s+([a-záéíóúñü]+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _ES_3SG_VERBS:
            repl = _match_case(m.group(1), "él")
            hits.append(
                MultilangHit(
                    category="spelling",
                    rule_id="es_accent_el",
                    message="Subject pronoun 'él' ('he') requires an accent mark.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                    card_title="Correct spelling",
                )
            )
    for m in re.finditer(r"\b(esta)\s+([a-záéíóúñü]+)\b", src, re.IGNORECASE):
        nxt = m.group(2).lower()
        if nxt in _ES_ESTA_STATE_FOLLOWERS or nxt.endswith(("ando", "iendo")):
            repl = _match_case(m.group(1), "está")
            hits.append(
                MultilangHit(
                    category="spelling",
                    rule_id="es_accent_esta",
                    message="Verb 'está' ('is') requires an accent mark.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                    card_title="Correct spelling",
                )
            )
    for m in re.finditer(r"¿\s*(que|como|donde|cuando|quien|quienes|cual|cuanto|cuanta)\b", src, re.IGNORECASE):
        w = m.group(1)
        repl = _match_case(w, _ES_QUESTION_ACCENTS[w.lower()])
        hits.append(
            MultilangHit(
                category="spelling",
                rule_id="es_accent_interrogative",
                message=f"Interrogative '{repl}' requires an accent mark inside questions.",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
                card_title="Correct spelling",
            )
        )

    return hits


# ======================================================================
# 4. FRENCH (`fr`)
# ======================================================================
_FR_ASPIRATE_H = {
    "héros", "heros", "hibou", "haricot", "haricots", "haut", "haute", "hauteur",
    "hasard", "honte", "huit", "haine", "hache", "hanche", "hall", "handicap",
    "hamster", "haie", "hangar", "harpe", "hâte", "hausse", "hockey", "hollande",
}
_FR_VOWEL_CHARS = set("aeiouyàâäéèêëîïôöùûüœæ")
_FR_A_PREP_FOLLOWERS = {
    "paris", "lyon", "marseille", "londres", "la", "l", "manger", "boire", "faire",
    "voir", "dire", "lire", "écrire", "ecrire", "aller", "venir", "prendre", "savoir",
    "bientôt", "bientot", "demain", "midi", "minuit", "côté", "cote", "cause",
    "partir", "travers", "temps", "droite", "gauche", "pied", "vélo", "velo",
}
_FR_OU_PLACE_PREV = {"là", "la", "d", "jour", "moment", "endroit", "lieu", "pays", "ville", "maison", "n'importe"}
_FR_REFLEXIVE_VERBS = {
    "lever", "lève", "leve", "laver", "lave", "souvenir", "souvient", "tromper",
    "trompe", "trouver", "trouve", "passer", "passe", "sentir", "sent", "rendre",
    "rend", "demander", "demande", "calmer", "calme", "coucher", "couche",
    "réveiller", "reveiller", "promener", "promène", "reposer", "repose", "taiser", "tait",
}
_FR_CE_NOUNS = {
    "livre", "jour", "matin", "soir", "temps", "monde", "problème", "probleme",
    "projet", "travail", "chat", "chien", "garçon", "garcon", "film", "pays",
    "moment", "sujet", "point", "cas", "texte", "mot", "que", "qui", "sont",
}


def _fr_needs_elision(next_word: str) -> bool:
    low = next_word.lower()
    if not low:
        return False
    if low in _FR_ASPIRATE_H:
        return False
    return low[0] in _FR_VOWEL_CHARS or low[0] == "h"


def check_french(src: str) -> list[MultilangHit]:
    hits: list[MultilangHit] = []

    # 1. Mandatory contractions (`de le -> du`, `de les -> des`, `à le -> au`, `à les -> aux`)
    #    Skip `de le <vowel>` / `à le <vowel>` because elision (`de l'` / `à l'`) applies instead!
    for m in re.finditer(r"\b(de)\s+(le)\s+([a-zàâäéèêëîïôöùûüœæç-]+)\b", src, re.IGNORECASE):
        nxt = m.group(3)
        if _fr_needs_elision(nxt):
            repl = f"{m.group(1)} l'{nxt}"
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_elision",
                    message=f"Elide 'le' before vowel/mute-h word '{nxt}' ('{repl}').",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                )
            )
        else:
            repl = f"{_match_case(m.group(1), 'du')} {nxt}"
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_contraction_du",
                    message="Contract 'de le' to 'du' in French.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                )
            )
    for m in re.finditer(r"\b(à)\s+(le)\s+([a-zàâäéèêëîïôöùûüœæç-]+)\b", src, re.IGNORECASE):
        nxt = m.group(3)
        if _fr_needs_elision(nxt):
            repl = f"{m.group(1)} l'{nxt}"
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_elision",
                    message=f"Elide 'le' before vowel/mute-h word '{nxt}' ('{repl}').",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                )
            )
        else:
            repl = f"{_match_case(m.group(1), 'au')} {nxt}"
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_contraction_au",
                    message="Contract 'à le' to 'au' in French.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(repl,),
                )
            )
    for m in re.finditer(r"\b(de)\s+(les)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "des")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_contraction_des",
                message="Contract 'de les' to 'des' in French.",
                start=m.start(),
                end=m.end(),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b(à)\s+(les)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(1), "aux")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_contraction_aux",
                message="Contract 'à les' to 'aux' in French.",
                start=m.start(),
                end=m.end(),
                replacements=(repl,),
            )
        )

    # 2. Elision (`le ami -> l'ami`, `la école -> l'école`, `je aime -> j'aime`, `de eau -> d'eau`, `que il -> qu'il`, `ne est -> n'est`)
    elided_spans = [(h.start, h.end) for h in hits]
    for m in re.finditer(r"\b(le|la|de|je|me|te|se|ne|que)\s+([a-zàâäéèêëîïôöùûüœæç'-]+)\b", src, re.IGNORECASE):
        if any(s <= m.start() and m.end() <= e for s, e in elided_spans):
            continue
        w1 = m.group(1)
        w2 = m.group(2)
        if not _fr_needs_elision(w2):
            continue
        # Skip `je`/`me`/`te`/`se`/`ne` before non-verb words? No, in French elision is phonetic regardless of POS!
        # Only guard against `le oui`, `le onze`, `le yaourt`
        if w2.lower() in ("oui", "onze", "onzième", "yaourt", "yoga", "un"):
            continue
        stem = w1[:-1] if w1.lower() != "que" else w1[:-1]
        repl = f"{stem}'{w2}"
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_elision",
                message=f"Use elision before vowel or mute h: '{repl}'.",
                start=m.start(),
                end=m.end(),
                replacements=(repl,),
            )
        )

    # 3. `a` vs `à`
    for m in re.finditer(r"\b(il|elle|on|qui)\s+(à)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(2), "a")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_a_avoir",
                message="Use verb 'a' (avoir) without accent after subject pronoun.",
                start=m.start(2),
                end=m.end(2),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b(a)\s+([A-Za-zàâäéèêëîïôöùûüœæç]+)\b", src, re.IGNORECASE):
        prev_slice = src[: m.start(1)].rstrip()
        prev_word = prev_slice.split()[-1].lower() if prev_slice.split() else ""
        if prev_word in ("il", "elle", "on", "qui", "n'"):
            continue
        if m.group(2).lower() in _FR_A_PREP_FOLLOWERS:
            repl = _match_case(m.group(1), "à")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_a_preposition",
                    message=f"Use preposition 'à' (with grave accent) before '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )

    # 4. `ou` vs `où`
    for m in re.finditer(
        r"(?:^|[.!?]\s+|\n)(ou)\s+(est|sont|vas|allez|va|vont|habites|habitez|habite|es|êtes|sommes)\b",
        src,
        re.IGNORECASE,
    ):
        repl = _match_case(m.group(1), "où")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_ou_accent",
                message="Use 'où' ('where') with a grave accent instead of 'ou' ('or').",
                start=m.start(1),
                end=m.end(1),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b([a-zàâäéèêëîïôöùûüœæç']+)'?\s+(ou)\b", src, re.IGNORECASE):
        if m.group(1).lower() in _FR_OU_PLACE_PREV:
            repl = _match_case(m.group(2), "où")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_ou_accent",
                    message="Use 'où' ('where/when') with a grave accent here.",
                    start=m.start(2),
                    end=m.end(2),
                    replacements=(repl,),
                )
            )
    for m in re.finditer(r"\b(d')(ou)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(2), "où")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_ou_accent",
                message="Write 'd'où' with a grave accent.",
                start=m.start(2),
                end=m.end(2),
                replacements=(repl,),
            )
        )

    # 5. `et` vs `est`
    for m in re.finditer(r"\b(il|elle|on|ceci|cela|tout|c')\s*(et)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(2), "est")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_et_est",
                message="Use verb 'est' ('is') instead of conjunction 'et' ('and').",
                start=m.start(2),
                end=m.end(2),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b(toi|moi|lui|elle|nous|vous|noir|pain)\s+(est)\s+(moi|toi|elle|lui|vous|nous|blanc|beurre)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(2), "et")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_est_et",
                message="Use conjunction 'et' ('and') instead of verb 'est'.",
                start=m.start(2),
                end=m.end(2),
                replacements=(repl,),
            )
        )

    # 6. `ce` vs `se`
    for m in re.finditer(r"\b(ce)\s+([a-zàâäéèêëîïôöùûüœæç]+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _FR_REFLEXIVE_VERBS:
            repl = _match_case(m.group(1), "se")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_ce_se",
                    message=f"Use reflexive pronoun 'se' before verb '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )
    for m in re.finditer(r"\b(il|elle|on|ils|elles)\s+(ce)\b", src, re.IGNORECASE):
        repl = _match_case(m.group(2), "se")
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="fr_ce_se",
                message="Use reflexive pronoun 'se' after subject pronoun.",
                start=m.start(2),
                end=m.end(2),
                replacements=(repl,),
            )
        )
    for m in re.finditer(r"\b(se)\s+([a-zàâäéèêëîïôöùûüœæç']+)\b", src, re.IGNORECASE):
        if m.group(2).lower() in _FR_CE_NOUNS or m.group(2).lower().startswith("n'est"):
            repl = _match_case(m.group(1), "ce")
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="fr_se_ce",
                    message=f"Use demonstrative 'ce' before '{m.group(2)}'.",
                    start=m.start(1),
                    end=m.end(1),
                    replacements=(repl,),
                )
            )

    # 7. French typographic spacing before `; : ? !`
    for m in re.finditer(r"([A-Za-zÀ-ÿ0-9])([;:?!])", src):
        punct = m.group(2)
        # Skip URL schemes (`http://`, `https://`) and clock times (`12:30`)
        if punct == ":":
            after_char = src[m.end() : m.end() + 1]
            if after_char == "/" or (m.group(1).isdigit() and after_char.isdigit()):
                continue
        hits.append(
            MultilangHit(
                category="style",
                rule_id="fr_punct_space",
                message=f"French typography puts a space before '{punct}'.",
                start=m.start(),
                end=m.end(),
                replacements=(f"{m.group(1)} {punct}",),
                severity="info",
                card_title="Improve your text",
            )
        )

    return hits


# ======================================================================
# 5. JAPANESE (`ja`)
# ======================================================================
_JA_WA_TOPIC_PATTERNS: tuple[tuple[str, str], ...] = (
    ("私わ", "私は"),
    ("わたしわ", "わたしは"),
    ("僕わ", "僕は"),
    ("ぼくわ", "ぼくは"),
    ("彼わ", "彼は"),
    ("彼女わ", "彼女は"),
    ("これわ", "これは"),
    ("それわ", "それは"),
    ("あれわ", "あれは"),
    ("今日わ", "今日は"),
    ("明日わ", "明日は"),
    ("ここでわ", "ここでは"),
    ("それでわ", "それでは"),
    ("こんにちわ", "こんにちは"),
    ("こんばんわ", "こんばんは"),
)
_JA_WO_OBJECT_RE = re.compile(
    r"([一-龯ァ-ヴー々]{1,8})(お)(食べ|飲[みむん]|読[みむん]|見|聞[きくい]|聴[きくい]|書[きくい]|買[いうっ]|作[りるっ]|使[いうっ]|学[びぶん]|勉強|開[けく]|閉[めむ]|探[しす]|持[ちつっ]|送[りるっ]|話[しす])"
)
_JA_DOUBLED_PARTICLE_RE = re.compile(
    r"(?:([一-龯ァ-ヴー々])(はは)|(をを|がが|にに|でで|へへ|のの))"
)
_JA_POLITE_END_RE = re.compile(r"(?:です|ます|ました|ません|でした|でしょう|ください|ございます)[。！？!?]?$")
_JA_PLAIN_END_RE = re.compile(
    r"(?:だ|だった|である|ではない|じゃない|ない|(?<!まし)(?<!でし)た|食べる|飲む|行く|来る|する|読む|書く|見る|買う|作る|話す|走る|寝る|起きる)[。！？!?]?$"
)


def check_japanese(src: str) -> list[MultilangHit]:
    hits: list[MultilangHit] = []

    # 1. `は` vs `わ` topic/greeting confusion
    for wrong, right in _JA_WA_TOPIC_PATTERNS:
        for m in re.finditer(re.escape(wrong), src):
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="ja_wa_ha",
                    message=f"Use particle 'は' instead of 'わ': '{right}'.",
                    start=m.start(),
                    end=m.end(),
                    replacements=(right,),
                )
            )

    # 2. `を` vs `お` direct-object particle confusion
    for m in _JA_WO_OBJECT_RE.finditer(src):
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="ja_o_wo",
                message=f"Use direct-object particle 'を' instead of 'お' before '{m.group(3)}'.",
                start=m.start(2),
                end=m.end(2),
                replacements=("を",),
            )
        )

    # 3. Doubled particles (`をを`, `がが`, `にに`, `でで`, `へへ`, `のの`, `<kanji>はは`)
    for m in _JA_DOUBLED_PARTICLE_RE.finditer(src):
        if m.group(2):
            p_start, p_end = m.start(2), m.end(2)
            single = m.group(2)[0]
        else:
            p_start, p_end = m.start(3), m.end(3)
            single = m.group(3)[0]
        hits.append(
            MultilangHit(
                category="grammar",
                rule_id="ja_doubled_particle",
                message=f"Doubled particle '{src[p_start:p_end]}' — keep a single '{single}'.",
                start=p_start,
                end=p_end,
                replacements=(single,),
            )
        )

    # 4. Polite (`です/ます`) vs Plain (`だ/る`) register mixing across sentences
    sent_styles: list[tuple[str, int, int, str]] = []
    for m in re.finditer(r"[^。！？!?\n]+[。！？!?]?", src):
        raw_s = m.group(0)
        s = raw_s.strip()
        if not s:
            continue
        lead_ws = len(raw_s) - len(raw_s.lstrip())
        s_start = m.start() + lead_ws
        s_end = s_start + len(s)
        if _JA_POLITE_END_RE.search(s):
            sent_styles.append(("polite", s_start, s_end, s))
        elif _JA_PLAIN_END_RE.search(s):
            sent_styles.append(("plain", s_start, s_end, s))

    polite_cnt = sum(1 for st, *_ in sent_styles if st == "polite")
    plain_cnt = sum(1 for st, *_ in sent_styles if st == "plain")
    if polite_cnt > 0 and plain_cnt > 0:
        # Flag the minority register (if tied, keep the opening sentence's register as baseline)
        dominant = "polite" if polite_cnt > plain_cnt else ("plain" if plain_cnt > polite_cnt else sent_styles[0][0])
        for st, s_start, s_end, _ in sent_styles:
            if st != dominant:
                want_desc = "polite (です/ます)" if dominant == "polite" else "plain (だ/る)"
                hits.append(
                    MultilangHit(
                        category="style",
                        rule_id="ja_style_mix",
                        message=f"Mixed polite (です/ます) and plain (だ/る) forms — keep consistent {want_desc} register.",
                        start=s_start,
                        end=s_end,
                        replacements=(),
                        severity="warning",
                        card_title="Improve delivery",
                    )
                )

    # 5. Unmatched Japanese corner brackets `「」` and `『』`
    for open_ch, close_ch in (("「", "」"), ("『", "』")):
        stack: list[int] = []
        for idx, ch in enumerate(src):
            if ch == open_ch:
                stack.append(idx)
            elif ch == close_ch:
                if stack:
                    stack.pop()
                else:
                    hits.append(
                        MultilangHit(
                            category="grammar",
                            rule_id="ja_unmatched_bracket",
                            message=f"Closing bracket '{close_ch}' has no matching '{open_ch}'.",
                            start=idx,
                            end=idx + 1,
                            replacements=("",),
                        )
                    )
        for open_idx in stack:
            hits.append(
                MultilangHit(
                    category="grammar",
                    rule_id="ja_unmatched_bracket",
                    message=f"Unclosed bracket '{open_ch}' — add a matching '{close_ch}'.",
                    start=open_idx,
                    end=open_idx + 1,
                    replacements=(),
                )
            )

    return hits


def check_multilang(src: str, lang: str) -> list[MultilangHit]:
    """Dispatch deterministic non-AI grammar checking for `tl`, `hil`, `es`, `fr`, `ja`."""
    code = (lang or "").strip().lower()
    if code == "tl":
        return check_tagalog(src)
    if code == "hil":
        return check_hiligaynon(src)
    if code == "es":
        return check_spanish(src)
    if code == "fr":
        return check_french(src)
    if code == "ja":
        return check_japanese(src)
    raise ValueError(f"Unsupported multilang grammar code: {lang!r}")

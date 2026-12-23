"""Finite-State Morphological Decomposition Matrix for Tagalog (`tl`) & Hiligaynon (`hil`).

100% deterministic, zero AI:
- Models prefixes, infixes, suffixes, circumfixes, CV-/V-reduplication,
  and enclitic clusters as a finite-state decomposition matrix scored by
  an explicit Affix × POS compatibility matrix `M`.
- Outputs structured feature vectors:
  `(surface, root, focus_role, aspect_tense, polarity, affixes, enclitics, score, lex_entry)`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

# ----------------------------------------------------------------------
# Enclitic Cluster Table (slot order, TL <-> HIL mapping, EN gloss, role)
# ----------------------------------------------------------------------
# Slot order reflects standard Austronesian second-position clitic ordering:
# 1: aspectual (na/pa)  2: limitative/intensifier (lang/gid)  3: additive/comparative (man/naman/din)
# 4: evidential/mirative (gali/pala/kuno/daw)  5: interrogative/polite (ba/po/anay)
ENCLITIC_MATRIX: dict[str, dict[str, Any]] = {
    "na": {"slot": 1, "tl": "na", "hil": "na", "en": "already", "role": "aspect_change"},
    "pa": {"slot": 1, "tl": "pa", "hil": "pa", "en": "still", "role": "aspect_cont"},
    "lang": {"slot": 2, "tl": "lang", "hil": "lang", "en": "only", "role": "limitative"},
    "lamang": {"slot": 2, "tl": "lamang", "hil": "lang", "en": "only", "role": "limitative"},
    "gid": {"slot": 2, "tl": "talaga", "hil": "gid", "en": "really", "role": "intensifier"},
    "guid": {"slot": 2, "tl": "talaga", "hil": "gid", "en": "really", "role": "intensifier"},
    "talaga": {"slot": 2, "tl": "talaga", "hil": "gid", "en": "really", "role": "intensifier"},
    "man": {"slot": 3, "tl": "din", "hil": "man", "en": "also", "role": "additive"},
    "din": {"slot": 3, "tl": "din", "hil": "man", "en": "also", "role": "additive"},
    "rin": {"slot": 3, "tl": "rin", "hil": "man", "en": "also", "role": "additive"},
    "naman": {"slot": 3, "tl": "naman", "hil": "man", "en": "also", "role": "contrastive"},
    "gihapon": {"slot": 3, "tl": "pa rin", "hil": "gihapon", "en": "still", "role": "continuative"},
    "gali": {"slot": 4, "tl": "pala", "hil": "gali", "en": "actually", "role": "mirative"},
    "pala": {"slot": 4, "tl": "pala", "hil": "gali", "en": "actually", "role": "mirative"},
    "kuno": {"slot": 4, "tl": "daw", "hil": "kuno", "en": "reportedly", "role": "evidential"},
    "daw": {"slot": 4, "tl": "daw", "hil": "kuno", "en": "reportedly", "role": "evidential"},
    "raw": {"slot": 4, "tl": "raw", "hil": "kuno", "en": "reportedly", "role": "evidential"},
    "anay": {"slot": 4, "tl": "muna", "hil": "anay", "en": "first", "role": "temporal"},
    "muna": {"slot": 4, "tl": "muna", "hil": "anay", "en": "first", "role": "temporal"},
    "ba": {"slot": 5, "tl": "ba", "hil": "", "en": "", "role": "interrogative"},
    "po": {"slot": 5, "tl": "po", "hil": "", "en": "", "role": "polite"},
    "ho": {"slot": 5, "tl": "ho", "hil": "", "en": "", "role": "polite"},
    "sana": {"slot": 5, "tl": "sana", "hil": "tani", "en": "hopefully", "role": "optative"},
    "tani": {"slot": 5, "tl": "sana", "hil": "tani", "en": "hopefully", "role": "optative"},
}

ENCLITIC_SET: frozenset[str] = frozenset(ENCLITIC_MATRIX.keys())

# ----------------------------------------------------------------------
# Affix Feature Tables: (affix, focus_role, aspect_tense, affix_class)
# ----------------------------------------------------------------------
CIRCUMFIX_RULES: tuple[tuple[str, str, str, str, str], ...] = (
    # (prefix, suffix, focus_role, aspect_tense, affix_class)
    ("pinag", "an", "locative", "completed", "verb_loc"),
    ("gina", "an", "locative", "progressive", "verb_loc"),
    ("gina", "han", "locative", "progressive", "verb_loc"),
    ("gin", "an", "locative", "completed", "verb_loc"),
    ("gin", "han", "locative", "completed", "verb_loc"),
    ("pag", "an", "nominal", "base", "nom_circ"),
    ("pag", "han", "nominal", "base", "nom_circ"),
    ("ka", "an", "nominal", "base", "nom_circ"),
    ("ka", "han", "nominal", "base", "nom_circ"),
    ("ma", "an", "locative", "contemplative", "verb_loc"),
    ("na", "an", "locative", "completed", "verb_loc"),
)

PREFIX_RULES: tuple[tuple[str, str, str, str], ...] = (
    # Ordered longest-first: (prefix, focus_role, aspect_tense, affix_class)
    ("nakapag", "actor", "completed", "verb_act"),
    ("makapag", "actor", "potential", "verb_act"),
    ("pinaka", "stative", "superlative", "adj_deg"),
    ("nakaka", "actor", "progressive", "verb_act"),
    ("nagpa", "causative", "completed", "verb_act"),
    ("magpa", "causative", "contemplative", "verb_act"),
    ("ginpa", "causative", "completed", "verb_pat"),
    ("naga", "actor", "progressive", "verb_act"),
    ("maga", "actor", "contemplative", "verb_act"),
    ("gina", "patient", "progressive", "verb_pat"),
    ("naka", "actor", "completed", "verb_act"),
    ("maka", "actor", "potential", "verb_act"),
    ("nag", "actor", "completed", "verb_act"),
    ("mag", "actor", "contemplative", "verb_act"),
    ("gin", "patient", "completed", "verb_pat"),
    ("pag", "nominal", "base", "nom_pref"),
    ("ipa", "benefactive", "contemplative", "verb_ben"),
    ("na", "stative", "completed", "verb_stat"),
    ("ma", "stative", "contemplative", "verb_stat"),
    ("um", "actor", "completed", "verb_act"),
    ("in", "patient", "completed", "verb_pat"),
    ("i", "benefactive", "contemplative", "verb_ben"),
)

INFIX_RULES: tuple[tuple[str, str, str, str], ...] = (
    ("um", "actor", "completed", "verb_act"),
    ("in", "patient", "completed", "verb_pat"),
)

SUFFIX_RULES: tuple[tuple[str, str, str, str], ...] = (
    ("han", "locative", "contemplative", "verb_loc"),
    ("hin", "patient", "contemplative", "verb_pat"),
    ("hon", "patient", "contemplative", "verb_pat"),
    ("an", "locative", "contemplative", "verb_loc"),
    ("in", "patient", "contemplative", "verb_pat"),
    ("on", "patient", "contemplative", "verb_pat"),
)

# ----------------------------------------------------------------------
# Morphological Compatibility Matrix M[affix_class][root_pos] -> score
# ----------------------------------------------------------------------
AFFIX_POS_MATRIX: dict[str, dict[str, float]] = {
    "exact": {"verb": 5.0, "noun": 5.0, "adjective": 5.0, "adverb": 5.0, "pronoun": 5.5, "conjunction": 5.5, "marker": 5.5, "enclitic": 5.5, "interrogative": 5.5, "linker": 5.5},
    "linker": {"noun": 4.2, "adjective": 4.5, "verb": 3.2, "pronoun": 4.0},
    "verb_act": {"verb": 4.8, "noun": 2.4, "adjective": 1.4},
    "verb_pat": {"verb": 4.7, "noun": 2.2, "adjective": 1.2},
    "verb_loc": {"verb": 4.4, "noun": 2.4, "adjective": 1.6},
    "verb_ben": {"verb": 4.3, "noun": 2.0, "adjective": 1.0},
    "verb_stat": {"adjective": 4.4, "verb": 4.2, "noun": 2.2},
    "adj_deg": {"adjective": 4.6, "noun": 1.5, "verb": 1.2},
    "nom_pref": {"verb": 4.2, "noun": 3.0, "adjective": 2.0},
    "nom_circ": {"adjective": 4.4, "verb": 3.8, "noun": 3.4},
}


@dataclass
class MorphFeatureVector:
    surface: str
    root: str
    focus_role: str = "base"        # actor | patient | locative | benefactive | stative | nominal | base
    aspect_tense: str = "base"      # completed | progressive | contemplative | potential | superlative | base
    polarity: str = "affirmative"   # affirmative | negative
    affixes: list[str] = field(default_factory=list)
    enclitics: list[str] = field(default_factory=list)
    score: float = 0.0
    lex_entry: dict[str, Any] | None = None


def _strip_redup(stem: str) -> tuple[str, str] | None:
    """Detect Tagalog/Hiligaynon V-, CV-, ngV-, and consonant-cluster C1V-reduplication.

    Examples:
    - `aaral` -> `('aral', 'REDUP(a-)')`
    - `babasa` -> `('basa', 'REDUP(ba-)')`
    - `tatrabaho` -> `('trabaho', 'REDUP(ta-)')`
    - `paplano` -> `('plano', 'REDUP(pa-)')`
    - `ngingiti` -> `('ngiti', 'REDUP(ngi-)')`
    """
    vowels = "aeiou"
    if len(stem) >= 4 and stem[0] in vowels and stem[0] == stem[1]:
        return stem[1:], f"REDUP({stem[0]}-)"
    if len(stem) >= 6 and stem[:3] == stem[3:6] and stem.startswith("ng"):
        return stem[3:], f"REDUP({stem[:3]}-)"
    if len(stem) >= 5 and stem[:2] == stem[2:4]:
        return stem[2:], f"REDUP({stem[:2]}-)"
    # Consonant-cluster CV-reduplication: C1 + V + C1 + C2 + V... (`tatrabaho -> trabaho`, `paplano -> plano`)
    if (
        len(stem) >= 5
        and stem[0] not in vowels
        and stem[1] in vowels
        and stem[2] == stem[0]
        and stem[3] not in vowels
        and stem[4] == stem[1]
    ):
        return stem[2:], f"REDUP({stem[:2]}-)"
    return None


def decompose_austronesian_matrix(
    word: str,
    source_lang: str,
    lookup_fn: Callable[[str, str], dict[str, Any] | None],
) -> MorphFeatureVector:
    """Decompose a Tagalog or Hiligaynon word using the Finite-State Affix Scoring Matrix."""
    w = (word or "").strip().lower()
    if not w:
        return MorphFeatureVector(surface="", root="", score=0.0)

    candidates: list[MorphFeatureVector] = []

    def _register(
        root: str,
        affixes: list[str],
        focus_role: str,
        aspect: str,
        affix_class: str,
        entry: dict[str, Any] | None,
        bonus: float = 0.0,
    ) -> None:
        if entry is None:
            return
        pos = str(entry.get("pos", "noun")).lower()
        mat_score = AFFIX_POS_MATRIX.get(affix_class, {}).get(pos, 1.0)
        resolved_entry = entry
        if affix_class in ("verb_act", "verb_pat", "verb_loc", "verb_ben") and pos == "noun":
            # Verbal affixes (`umulan`, `nagtubig`, `nag-obra`) verbalize noun roots cleanly
            resolved_entry = {**entry, "pos": "verb"}
            mat_score = max(mat_score, 4.2)
        # Prefer richer / exact matches and penalize overly short accidental 2-char stems
        len_pen = -1.2 if len(root) <= 2 else 0.0
        total = mat_score + bonus + len_pen
        candidates.append(
            MorphFeatureVector(
                surface=w,
                root=root,
                focus_role=focus_role,
                aspect_tense=aspect,
                polarity="affirmative",
                affixes=affixes,
                score=total,
                lex_entry=resolved_entry,
            )
        )

    # 1. Exact headword match
    exact = lookup_fn(source_lang, w)
    if exact is not None:
        _register(w, [], "base", "base", "exact", exact, bonus=0.6)

    # 2. Enclitic linker `-ng` (Tagalog `magandang`, `malaking`, `batang`)
    if w.endswith("ng") and len(w) > 4:
        stem = w[:-2]
        _register(stem, ["-ng"], "base", "base", "linker", lookup_fn(source_lang, stem), bonus=0.2)

    # 3. Circumfix rules (`ka-...-an`, `pag-...-an`, `gin-...-an`, `gina-...-an`)
    for pref, suf, role, aspect, aclass in CIRCUMFIX_RULES:
        if w.startswith(pref) and w.endswith(suf) and len(w) > len(pref) + len(suf) + 2:
            mid = w[len(pref) : -len(suf)].lstrip("-")
            if not mid:
                continue
            hit = lookup_fn(source_lang, mid)
            _register(mid, [f"{pref}-", f"-{suf}"], role, aspect, aclass, hit, bonus=0.35)
            # Austronesian suffix vowel raising (`o -> u` before `-an`/`-in`/`-on`: `tulung -> tulong`, `kaun -> kaon`)
            if hit is None and "u" in mid:
                u_idx = mid.rfind("u")
                alt = mid[:u_idx] + "o" + mid[u_idx + 1 :]
                _register(alt, [f"{pref}-", f"-{suf}"], role, aspect, aclass, lookup_fn(source_lang, alt), bonus=0.25)
            rd = _strip_redup(mid)
            if rd is not None:
                r_stem, r_tag = rd
                eff_asp = "progressive" if pref in ("gina", "gin", "pinag") else aspect
                _register(r_stem, [f"{pref}-", r_tag, f"-{suf}"], role, eff_asp, aclass, lookup_fn(source_lang, r_stem), bonus=0.3)

    # 4. Prefix + optional CV-/V-reduplication
    for pref, role, aspect, aclass in PREFIX_RULES:
        if w.startswith(pref) and len(w) > len(pref) + 2:
            rest = w[len(pref) :].lstrip("-")
            if not rest:
                continue
            hit = lookup_fn(source_lang, rest)
            _register(rest, [f"{pref}-"], role, aspect, aclass, hit, bonus=0.25)
            rd = _strip_redup(rest)
            if rd is not None:
                r_stem, r_tag = rd
                eff_asp = "contemplative" if pref.startswith(("mag", "maga", "ipa")) else "progressive"
                _register(r_stem, [f"{pref}-", r_tag], role, eff_asp, aclass, lookup_fn(source_lang, r_stem), bonus=0.4)

    # 5. Infix (`<um>`, `<in>`) + optional CV-reduplication (`kumakain`, `binabasa`, `sumulat`)
    for inf, role, aspect, aclass in INFIX_RULES:
        if len(w) > 4 and w[1:3] == inf:
            rest = w[0] + w[3:]
            hit = lookup_fn(source_lang, rest)
            _register(rest, [f"<{inf}>"], role, aspect, aclass, hit, bonus=0.3)
            rd = _strip_redup(rest)
            if rd is not None:
                r_stem, r_tag = rd
                _register(r_stem, [f"<{inf}>", r_tag], role, "progressive", aclass, lookup_fn(source_lang, r_stem), bonus=0.45)

    # 6. Suffixes (`-an`, `-in`, `-on`, `-hon`, `-han`, `-hin`) + optional CV-reduplication (`babasahin`, `kakainin`)
    for suf, role, aspect, aclass in SUFFIX_RULES:
        if w.endswith(suf) and len(w) > len(suf) + 2:
            stem = w[: -len(suf)]
            hit = lookup_fn(source_lang, stem)
            _register(stem, [f"-{suf}"], role, aspect, aclass, hit, bonus=0.15)
            rd = _strip_redup(stem)
            if rd is not None:
                r_stem, r_tag = rd
                _register(r_stem, [r_tag, f"-{suf}"], role, "contemplative", aclass, lookup_fn(source_lang, r_stem), bonus=0.3)

    # 7. Standalone CV-reduplication (Tagalog contemplated future: `kakain`, `babasa`, `pupunta`)
    rd_bare = _strip_redup(w)
    if rd_bare is not None:
        r_stem, r_tag = rd_bare
        _register(r_stem, [r_tag], "actor", "contemplative", "verb_act", lookup_fn(source_lang, r_stem), bonus=0.2)

    if candidates:
        candidates.sort(key=lambda c: (-c.score, len(c.affixes)))
        return candidates[0]

    return MorphFeatureVector(surface=w, root=w, focus_role="base", aspect_tense="base", score=0.0, lex_entry=None)


def sort_enclitic_cluster(enclitics: list[str]) -> list[str]:
    """Order an Austronesian enclitic cluster deterministically by canonical slot number."""
    return sorted(
        list(dict.fromkeys(e.lower() for e in enclitics if e.lower() in ENCLITIC_MATRIX)),
        key=lambda e: int(ENCLITIC_MATRIX[e]["slot"]),
    )


def map_enclitic(word: str, target_lang: str) -> str:
    """Translate an enclitic cleanly to `tl`, `hil`, or `en` without losing nuance."""
    meta = ENCLITIC_MATRIX.get((word or "").lower())
    if not meta:
        return word
    return str(meta.get(target_lang, ""))

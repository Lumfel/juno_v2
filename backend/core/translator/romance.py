"""Pure-Algorithm Romance (French <-> Spanish & English <-> Romance) Morphology & Transfer.

Handles:
- Direct `fr <-> es` gender agreement (`le/la/un/une` <-> `el/la/un/una`) and noun-adjective agreement.
- Pre-nominal vs post-nominal adjective ordering (`[Adj][Noun]` in EN <-> `[Noun][Adj]` in FR/ES).
- Regular & high-frequency irregular Romance verb stemming and conjugation (`present`, `completed`, `progressive`, `contemplative`).
- French elisions/contractions (`j'ai`, `l'eau`, `d'un`, `au`, `du`) and Spanish contractions (`del`, `al`).
"""

from __future__ import annotations

from typing import Any, Literal

RomanceLang = Literal["fr", "es"]

# Subject person tags: "1s", "2s", "3s", "1p", "2p", "3p"
FR_SUBJECT_PERSON: dict[str, str] = {
    "je": "1s",
    "j'": "1s",
    "tu": "2s",
    "il": "3s",
    "elle": "3s",
    "on": "3s",
    "nous": "1p",
    "vous": "2p",
    "ils": "3p",
    "elles": "3p",
}

ES_SUBJECT_PERSON: dict[str, str] = {
    "yo": "1s",
    "tú": "2s",
    "tu": "2s",
    "él": "3s",
    "el": "3s",
    "ella": "3s",
    "usted": "3s",
    "nosotros": "1p",
    "nosotras": "1p",
    "vosotros": "2p",
    "ellos": "3p",
    "ellas": "3p",
    "ustedes": "3p",
}

EN_SUBJECT_PERSON: dict[str, str] = {
    "i": "1s",
    "you": "2s",
    "he": "3s",
    "she": "3s",
    "we": "1p",
    "they": "3p",
}

# Pre-nominal adjectives in French (BANGS)
FR_PRENOMINAL_ADJ = {"bon", "beau", "grand", "petit", "nouveau", "vieux"}

# Irregular feminine forms
_FR_FEM_ADJ: dict[str, str] = {
    "bon": "bonne",
    "beau": "belle",
    "nouveau": "nouvelle",
    "vieux": "vieille",
    "blanc": "blanche",
    "doux": "douce",
    "heureux": "heureuse",
    "délicieux": "délicieuse",
    "silencieux": "silencieuse",
}

# High-frequency irregular present conjugations (lemma -> {person: surface})
_FR_IRREG_PRESENT: dict[str, dict[str, str]] = {
    "aller": {"1s": "vais", "2s": "vas", "3s": "va", "1p": "allons", "2p": "allez", "3p": "vont"},
    "avoir": {"1s": "ai", "2s": "as", "3s": "a", "1p": "avons", "2p": "avez", "3p": "ont"},
    "être": {"1s": "suis", "2s": "es", "3s": "est", "1p": "sommes", "2p": "êtes", "3p": "sont"},
    "faire": {"1s": "fais", "2s": "fais", "3s": "fait", "1p": "faisons", "2p": "faites", "3p": "font"},
    "boire": {"1s": "bois", "2s": "bois", "3s": "boit", "1p": "buvons", "2p": "buvez", "3p": "boivent"},
    "lire": {"1s": "lis", "2s": "lis", "3s": "lit", "1p": "lisons", "2p": "lisez", "3p": "lisent"},
    "écrire": {"1s": "écris", "2s": "écris", "3s": "écrit", "1p": "écrivons", "2p": "écrivez", "3p": "écrivent"},
    "voir": {"1s": "vois", "2s": "vois", "3s": "voit", "1p": "voyons", "2p": "voyez", "3p": "voient"},
    "venir": {"1s": "viens", "2s": "viens", "3s": "vient", "1p": "venons", "2p": "venez", "3p": "viennent"},
    "prendre": {"1s": "prends", "2s": "prends", "3s": "prend", "1p": "prenons", "2p": "prenez", "3p": "prennent"},
    "vouloir": {"1s": "veux", "2s": "veux", "3s": "veut", "1p": "voulons", "2p": "voulez", "3p": "veulent"},
    "savoir": {"1s": "sais", "2s": "sais", "3s": "sait", "1p": "savons", "2p": "savez", "3p": "savent"},
    "dormir": {"1s": "dors", "2s": "dors", "3s": "dort", "1p": "dormons", "2p": "dormez", "3p": "dorment"},
    "courir": {"1s": "cours", "2s": "cours", "3s": "court", "1p": "courons", "2p": "courez", "3p": "courent"},
    "attendre": {"1s": "attends", "2s": "attends", "3s": "attend", "1p": "attendons", "2p": "attendez", "3p": "attendent"},
    "apprendre": {"1s": "apprends", "2s": "apprends", "3s": "apprend", "1p": "apprenons", "2p": "apprenez", "3p": "apprennent"},
    "vivre": {"1s": "vis", "2s": "vis", "3s": "vit", "1p": "vivons", "2p": "vivez", "3p": "vivent"},
}

_ES_IRREG_PRESENT: dict[str, dict[str, str]] = {
    "ir": {"1s": "voy", "2s": "vas", "3s": "va", "1p": "vamos", "2p": "vais", "3p": "van"},
    "tener": {"1s": "tengo", "2s": "tienes", "3s": "tiene", "1p": "tenemos", "2p": "tenéis", "3p": "tienen"},
    "ser": {"1s": "soy", "2s": "eres", "3s": "es", "1p": "somos", "2p": "sois", "3p": "son"},
    "estar": {"1s": "estoy", "2s": "estás", "3s": "está", "1p": "estamos", "2p": "estáis", "3p": "están"},
    "hacer": {"1s": "hago", "2s": "haces", "3s": "hace", "1p": "hacemos", "2p": "hacéis", "3p": "hacen"},
    "venir": {"1s": "vengo", "2s": "vienes", "3s": "viene", "1p": "venimos", "2p": "venís", "3p": "vienen"},
    "ver": {"1s": "veo", "2s": "ves", "3s": "ve", "1p": "vemos", "2p": "veis", "3p": "ven"},
    "dar": {"1s": "doy", "2s": "das", "3s": "da", "1p": "damos", "2p": "dais", "3p": "dan"},
    "querer": {"1s": "quiero", "2s": "quieres", "3s": "quiere", "1p": "queremos", "2p": "queréis", "3p": "quieren"},
    "saber": {"1s": "sé", "2s": "sabes", "3s": "sabe", "1p": "sabemos", "2p": "sabéis", "3p": "saben"},
    "dormir": {"1s": "duermo", "2s": "duermes", "3s": "duerme", "1p": "dormimos", "2p": "dormís", "3p": "duermen"},
    "pensar": {"1s": "pienso", "2s": "piensas", "3s": "piensa", "1p": "pensamos", "2p": "pensáis", "3p": "piensan"},
}

# Build reverse lookup maps for irregular conjugated forms
_FR_SURFACE_TO_LEMMA: dict[str, tuple[str, str]] = {}
for _lem, _tbl in _FR_IRREG_PRESENT.items():
    for _p, _surf in _tbl.items():
        _FR_SURFACE_TO_LEMMA.setdefault(_surf, (_lem, "base"))

_ES_SURFACE_TO_LEMMA: dict[str, tuple[str, str]] = {}
for _lem, _tbl in _ES_IRREG_PRESENT.items():
    for _p, _surf in _tbl.items():
        _ES_SURFACE_TO_LEMMA.setdefault(_surf, (_lem, "base"))

# Common past participles / preterites
_FR_PAST_PART: dict[str, str] = {
    "boire": "bu",
    "lire": "lu",
    "écrire": "écrit",
    "voir": "vu",
    "prendre": "pris",
    "faire": "fait",
    "avoir": "eu",
    "savoir": "su",
    "vouloir": "voulu",
    "venir": "venu",
    "aller": "allé",
    "dormir": "dormi",
    "courir": "couru",
    "attendre": "attendu",
    "apprendre": "appris",
    "vivre": "vécu",
}

_ES_PRETERITE_1S: dict[str, str] = {
    "ir": "fui",
    "tener": "tuve",
    "hacer": "hice",
    "venir": "vine",
    "ver": "vi",
    "dar": "di",
    "querer": "quise",
    "saber": "supe",
}

_FR_PAST_PART_TO_LEMMA: dict[str, str] = {v: k for k, v in _FR_PAST_PART.items()}
_ES_PRETERITE_TO_LEMMA: dict[str, str] = {v: k for k, v in _ES_PRETERITE_1S.items()}

# Nouns whose grammatical gender differs between French and Spanish
ROMANCE_GENDER_OVERRIDES: dict[tuple[str, str], str] = {
    ("es", "mar"): "m",
    ("es", "camino"): "m",
    ("es", "idioma"): "m",
    ("es", "tarde"): "f",
    ("es", "mañana"): "f",
    ("fr", "mer"): "f",
    ("fr", "route"): "f",
    ("fr", "langue"): "f",
    ("fr", "matin"): "m",
    ("fr", "après-midi"): "m",
}

# Spanish feminine nouns starting with stressed `a-`/`ha-` that take masculine singular articles (`el agua`, `un agua`)
_ES_STRESSED_A_FEM = {"agua", "águila", "alma", "arma", "hambre", "área", "arte"}


def expand_romance_contractions(tokens: list[str], lang: RomanceLang) -> list[str]:
    """Expand French elisions (`j'aime`, `l'eau`, `au`) and Spanish (`del`, `al`)."""
    out: list[str] = []
    if lang == "fr":
        for tok in tokens:
            if tok == "au":
                out.extend(["à", "le"])
            elif tok == "du":
                out.extend(["de", "le"])
            elif tok == "aux":
                out.extend(["à", "les"])
            elif "'" in tok and len(tok) > 2:
                head, tail = tok.split("'", 1)
                if head == "j":
                    out.extend(["je", tail])
                elif head == "l":
                    out.extend(["le", tail])
                elif head == "d":
                    out.extend(["de", tail])
                elif head == "n":
                    out.extend(["ne", tail])
                else:
                    out.append(tok)
            else:
                out.append(tok)
    else:
        for tok in tokens:
            if tok == "del":
                out.extend(["de", "el"])
            elif tok == "al":
                out.extend(["a", "el"])
            else:
                out.append(tok)
    return out


def analyze_romance_word(
    word: str,
    lang: RomanceLang,
    lookup_fn: Any,
) -> tuple[str, list[str], str, dict[str, Any] | None]:
    """Analyze a French or Spanish surface form into `(root, affixes, aspect, lexicon_row)`."""
    # 1. Exact lexicon match
    direct = lookup_fn(lang, word)
    if direct is not None:
        return word, [], "base", direct

    # 2. Feminine / plural articles & pronouns
    if lang == "fr":
        fr_articles = {
            "la": ("le", ["[f]"]),
            "les": ("le", ["[pl]"]),
            "une": ("un", ["[f]"]),
            "des": ("un", ["[pl]"]),
            "ma": ("mon", ["[f]"]),
            "mes": ("mon", ["[pl]"]),
            "ta": ("ton", ["[f]"]),
            "tes": ("ton", ["[pl]"]),
            "elles": ("ils", ["[f]"]),
            "vous": ("tu", ["[polite]"]),
        }
        if word in fr_articles:
            root, aff = fr_articles[word]
            hit = lookup_fn("fr", root)
            if hit is not None:
                return root, aff, "base", hit

        # Irregular verb surface -> infinitive
        if word in _FR_SURFACE_TO_LEMMA:
            lem, asp = _FR_SURFACE_TO_LEMMA[word]
            hit = lookup_fn("fr", lem)
            if hit is not None:
                return lem, [f"-conj({word})"], asp, hit

        # Irregular French past participles (`bu`, `lu`, `vu`, `pris`, `fait`, etc.)
        if word in _FR_PAST_PART_TO_LEMMA:
            lem = _FR_PAST_PART_TO_LEMMA[word]
            hit = lookup_fn("fr", lem)
            if hit is not None:
                return lem, [f"-pp({word})"], "completed", hit

        # Feminine irregular adjectives -> masculine lemma
        for masc, fem in _FR_FEM_ADJ.items():
            if word in (fem, fem + "s"):
                hit = lookup_fn("fr", masc)
                if hit is not None:
                    return masc, ["[f]"], "base", hit

        # Regular -er verb conjugations (mange, manges, mangeons, mangez, mangent, mangé)
        for suf, asp in (
            ("ons", "base"),
            ("ez", "base"),
            ("ent", "base"),
            ("es", "base"),
            ("e", "base"),
            ("é", "completed"),
            ("ée", "completed"),
            ("ais", "completed"),
            ("ait", "completed"),
            ("erai", "contemplative"),
            ("era", "contemplative"),
        ):
            if word.endswith(suf) and len(word) > len(suf) + 2:
                stem = word[: -len(suf)]
                for cand in (stem + "er", stem[:-1] + "er" if stem.endswith("e") else ""):
                    if cand:
                        hit = lookup_fn("fr", cand)
                        if hit is not None and hit.get("pos") == "verb":
                            return cand, [f"-{suf}"], asp, hit

        # Regular plural / feminine noun & adjective stripping
        for suf, tag in (("es", "[f.pl]"), ("e", "[f]"), ("s", "[pl]"), ("x", "[pl]")):
            if word.endswith(suf) and len(word) > len(suf) + 2:
                stem = word[: -len(suf)]
                hit = lookup_fn("fr", stem)
                if hit is not None:
                    return stem, [tag], "base", hit

    else:  # Spanish
        es_articles = {
            "la": ("el", ["[f]"]),
            "los": ("el", ["[pl]"]),
            "las": ("el", ["[f.pl]"]),
            "una": ("un", ["[f]"]),
            "unos": ("un", ["[pl]"]),
            "unas": ("un", ["[f.pl]"]),
            "mis": ("mi", ["[pl]"]),
            "tus": ("tu", ["[pl]"]),
            "nuestra": ("nuestro", ["[f]"]),
            "ellas": ("ellos", ["[f]"]),
            "nosotras": ("nosotros", ["[f]"]),
        }
        if word in es_articles:
            root, aff = es_articles[word]
            hit = lookup_fn("es", root)
            if hit is not None:
                return root, aff, "base", hit

        if word in _ES_SURFACE_TO_LEMMA:
            lem, asp = _ES_SURFACE_TO_LEMMA[word]
            hit = lookup_fn("es", lem)
            if hit is not None:
                return lem, [f"-conj({word})"], asp, hit

        # Irregular Spanish 1s preterites (`fui`, `tuve`, `hice`, `vine`, `vi`, `di`, `quise`, `supe`)
        if word in _ES_PRETERITE_TO_LEMMA:
            lem = _ES_PRETERITE_TO_LEMMA[word]
            hit = lookup_fn("es", lem)
            if hit is not None:
                return lem, [f"-pret({word})"], "completed", hit

        # Regular -ar / -er / -ir conjugations (present, preterite, gerund, future)
        es_verb_suffixes: tuple[tuple[str, tuple[str, ...], str], ...] = (
            ("ando", ("ar",), "progressive"),
            ("iendo", ("er", "ir"), "progressive"),
            ("amos", ("ar",), "base"),
            ("emos", ("er",), "base"),
            ("imos", ("ir",), "base"),
            ("an", ("ar",), "base"),
            ("en", ("er", "ir"), "base"),
            ("as", ("ar",), "base"),
            ("es", ("er", "ir"), "base"),
            ("a", ("ar",), "base"),
            ("e", ("er", "ir"), "base"),
            ("o", ("ar", "er", "ir"), "base"),
            ("é", ("ar",), "completed"),
            ("ó", ("ar",), "completed"),
            ("í", ("er", "ir"), "completed"),
            ("ió", ("er", "ir"), "completed"),
            ("aré", ("ar",), "contemplative"),
            ("eré", ("er",), "contemplative"),
            ("iré", ("ir",), "contemplative"),
        )
        for suf, infs, asp in es_verb_suffixes:
            if word.endswith(suf) and len(word) > len(suf) + 1:
                stem = word[: -len(suf)]
                for inf in infs:
                    cand = stem + inf
                    hit = lookup_fn("es", cand)
                    if hit is not None and hit.get("pos") == "verb":
                        return cand, [f"-{suf}"], asp, hit

        # Feminine -a -> -o adjective/noun (hermosa -> hermoso, pequeña -> pequeño)
        if word.endswith("a") and len(word) > 3:
            cand = word[:-1] + "o"
            hit = lookup_fn("es", cand)
            if hit is not None:
                return cand, ["[f]"], "base", hit
        if word.endswith("as") and len(word) > 4:
            cand = word[:-2] + "o"
            hit = lookup_fn("es", cand)
            if hit is not None:
                return cand, ["[f.pl]"], "base", hit
        for suf, tag in (("es", "[pl]"), ("s", "[pl]")):
            if word.endswith(suf) and len(word) > len(suf) + 2:
                stem = word[: -len(suf)]
                hit = lookup_fn("es", stem)
                if hit is not None:
                    return stem, [tag], "base", hit

    return word, [], "base", None


def inflect_romance_article(lemma: str, target_lang: RomanceLang, gender: str, next_word: str) -> str:
    """Agree definite/indefinite articles (`le/la/l'`, `el/la`, `un/une/una`) with target noun gender."""
    low = lemma.lower()
    starts_vowel = bool(next_word) and next_word[:1].lower() in "aeiouyhâêîôûéèàœ"
    if target_lang == "fr":
        if low == "le":
            if starts_vowel and next_word[:1].lower() != "y":
                return "l'"
            return "la" if gender == "f" else "le"
        if low == "un":
            return "une" if gender == "f" else "un"
        if low == "mon":
            return "ma" if (gender == "f" and not starts_vowel) else "mon"
        if low == "ton":
            return "ta" if (gender == "f" and not starts_vowel) else "ton"
    else:
        nxt_low = (next_word or "").strip().lower()
        if low == "el":
            if nxt_low in _ES_STRESSED_A_FEM:
                return "el"
            return "la" if gender == "f" else "el"
        if low == "un":
            if nxt_low in _ES_STRESSED_A_FEM:
                return "un"
            return "una" if gender == "f" else "un"
        if low == "nuestro":
            return "nuestra" if gender == "f" else "nuestro"
    return lemma


def inflect_romance_adjective(lemma: str, target_lang: RomanceLang, gender: str) -> str:
    """Agree French or Spanish adjective with noun gender (`m` or `f`)."""
    if gender != "f" or not lemma or " " in lemma:
        return lemma
    low = lemma.lower()
    if target_lang == "fr":
        if low in _FR_FEM_ADJ:
            return _FR_FEM_ADJ[low]
        if low.endswith("e"):
            return low
        return low + "e"
    # Spanish
    if low.endswith("o"):
        return low[:-1] + "a"
    return low


def conjugate_romance_verb(lemma: str, aspect: str, target_lang: RomanceLang, person: str = "1s") -> str:
    """Conjugate a French or Spanish verb lemma according to subject person and aspect."""
    if not lemma or " " in lemma:
        return lemma
    p = person or "1s"

    if target_lang == "fr":
        if aspect == "completed":
            aux = {"1s": "ai", "2s": "as", "3s": "a", "1p": "avons", "2p": "avez", "3p": "ont"}.get(p, "ai")
            if lemma in _FR_PAST_PART:
                part = _FR_PAST_PART[lemma]
            elif lemma.endswith("er"):
                part = lemma[:-2] + "é"
            elif lemma.endswith("ir"):
                part = lemma[:-1]
            elif lemma.endswith("re"):
                part = lemma[:-2] + "u"
            else:
                part = lemma
            if lemma in ("aller", "venir"):
                aux = {"1s": "suis", "2s": "es", "3s": "est", "1p": "sommes", "2p": "êtes", "3p": "sont"}.get(p, "suis")
            return f"{aux} {part}"
        if aspect == "contemplative":
            aller_conj = _FR_IRREG_PRESENT["aller"].get(p, "vais")
            return f"{aller_conj} {lemma}"
        if lemma in _FR_IRREG_PRESENT:
            return _FR_IRREG_PRESENT[lemma].get(p, lemma)
        if lemma.endswith("er"):
            stem = lemma[:-2]
            endings = {"1s": "e", "2s": "es", "3s": "e", "1p": "ons", "2p": "ez", "3p": "ent"}
            end = endings.get(p, "e")
            if p == "1p" and stem.endswith("g"):
                return stem + "eons"
            return stem + end
        if lemma.endswith("ir"):
            stem = lemma[:-2]
            endings = {"1s": "is", "2s": "is", "3s": "it", "1p": "issons", "2p": "issez", "3p": "issent"}
            return stem + endings.get(p, "is")
        return lemma

    # Spanish
    if aspect == "progressive":
        estar = _ES_IRREG_PRESENT["estar"].get(p, "estoy")
        if lemma.endswith("ar"):
            ger = lemma[:-2] + "ando"
        elif lemma.endswith(("er", "ir")):
            ger = lemma[:-2] + "iendo"
        else:
            ger = lemma
        return f"{estar} {ger}"
    if aspect == "completed":
        if p == "1s" and lemma in _ES_PRETERITE_1S:
            return _ES_PRETERITE_1S[lemma]
        if lemma.endswith("ar"):
            stem = lemma[:-2]
            endings = {"1s": "é", "2s": "aste", "3s": "ó", "1p": "amos", "2p": "asteis", "3p": "aron"}
            return stem + endings.get(p, "é")
        if lemma.endswith(("er", "ir")):
            stem = lemma[:-2]
            endings = {"1s": "í", "2s": "iste", "3s": "ió", "1p": "imos", "2p": "isteis", "3p": "ieron"}
            return stem + endings.get(p, "í")
        return lemma
    if aspect == "contemplative":
        ir_conj = _ES_IRREG_PRESENT["ir"].get(p, "voy")
        return f"{ir_conj} a {lemma}"
    if lemma in _ES_IRREG_PRESENT:
        return _ES_IRREG_PRESENT[lemma].get(p, lemma)
    if lemma.endswith("ar"):
        stem = lemma[:-2]
        endings = {"1s": "o", "2s": "as", "3s": "a", "1p": "amos", "2p": "áis", "3p": "an"}
        return stem + endings.get(p, "o")
    if lemma.endswith("er"):
        stem = lemma[:-2]
        endings = {"1s": "o", "2s": "es", "3s": "e", "1p": "emos", "2p": "éis", "3p": "en"}
        return stem + endings.get(p, "o")
    if lemma.endswith("ir"):
        stem = lemma[:-2]
        endings = {"1s": "o", "2s": "es", "3s": "e", "1p": "imos", "2p": "ís", "3p": "en"}
        return stem + endings.get(p, "o")
    return lemma

"""Clause Segmentation Tree for Multi-Clause & Nested Relative Filipino (`tl`), Hiligaynon (`hil`), and English (`en`).

100% deterministic, zero AI:
- Segments complex sentences on coordinating and subordinating conjunctions
  (including Hiligaynon causal `kay`) into an ordered tree of `ClauseNode`s.
- Parses nested `na` / `nga` (and English `that` / `who` / `which`) relative clauses
  into child `ClauseNode`s attached to their parent clause via `__REL_<idx>__` anchors.
- Propagates overt matrix tense & per-clause polarity cleanly across sub-clauses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Connector specs: (connector_tokens_tuple, clause_relation, target_translations)
_CONNECTORS_BY_LANG: dict[str, list[tuple[tuple[str, ...], str, dict[str, str]]]] = {
    "tl": [
        (("kahit", "na"), "concessive", {"en": "even though", "hil": "bisan pa", "tl": "kahit na"}),
        (("dahil", "sa"), "causal_pp", {"en": "because of", "hil": "bangod sa", "tl": "dahil sa"}),
        (("para", "sa"), "purpose_pp", {"en": "for", "hil": "para sa", "tl": "para sa"}),
        (("dahil",), "causal", {"en": "because", "hil": "bangod", "tl": "dahil"}),
        (("sapagkat",), "causal", {"en": "because", "hil": "bangod", "tl": "sapagkat"}),
        (("kasi",), "causal", {"en": "because", "hil": "bangod", "tl": "kasi"}),
        (("kahit",), "concessive", {"en": "although", "hil": "bisan", "tl": "kahit"}),
        (("kung",), "conditional", {"en": "if", "hil": "kon", "tl": "kung"}),
        (("kapag",), "conditional", {"en": "when", "hil": "kon", "tl": "kapag"}),
        (("habang",), "temporal", {"en": "while", "hil": "samtang", "tl": "habang"}),
        (("upang",), "purpose", {"en": "so that", "hil": "agud", "tl": "upang"}),
        (("para",), "purpose", {"en": "so that", "hil": "para", "tl": "para"}),
        (("ngunit",), "adversative", {"en": "but", "hil": "apang", "tl": "ngunit"}),
        (("subalit",), "adversative", {"en": "however", "hil": "apang", "tl": "subalit"}),
        (("pero",), "adversative", {"en": "but", "hil": "pero", "tl": "pero"}),
        (("kaya",), "result", {"en": "so", "hil": "gani", "tl": "kaya"}),
        (("bago",), "temporal", {"en": "before", "hil": "antes", "tl": "bago"}),
        (("pagkatapos",), "temporal", {"en": "after", "hil": "pagkatapos", "tl": "pagkatapos"}),
        (("at",), "coordinating", {"en": "and", "hil": "kag", "tl": "at"}),
    ],
    "hil": [
        (("bisan", "pa"), "concessive", {"en": "even though", "tl": "kahit na", "hil": "bisan pa"}),
        (("bangod", "sa"), "causal_pp", {"en": "because of", "tl": "dahil sa", "hil": "bangod sa"}),
        (("tungod", "sa"), "causal_pp", {"en": "because of", "tl": "dahil sa", "hil": "tungod sa"}),
        (("para", "sa"), "purpose_pp", {"en": "for", "tl": "para sa", "hil": "para sa"}),
        (("bangod",), "causal", {"en": "because", "tl": "dahil", "hil": "bangod"}),
        (("tungod",), "causal", {"en": "because", "tl": "dahil", "hil": "tungod"}),
        (("kay",), "causal", {"en": "because", "tl": "dahil", "hil": "kay"}),
        (("bisan",), "concessive", {"en": "although", "tl": "kahit", "hil": "bisan"}),
        (("kon",), "conditional", {"en": "if", "tl": "kung", "hil": "kon"}),
        (("samtang",), "temporal", {"en": "while", "tl": "habang", "hil": "samtang"}),
        (("agud",), "purpose", {"en": "so that", "tl": "upang", "hil": "agud"}),
        (("para",), "purpose", {"en": "so that", "tl": "para", "hil": "para"}),
        (("apang",), "adversative", {"en": "but", "tl": "ngunit", "hil": "apang"}),
        (("pero",), "adversative", {"en": "but", "tl": "pero", "hil": "pero"}),
        (("gani",), "result", {"en": "so", "tl": "kaya", "hil": "gani"}),
        (("antes",), "temporal", {"en": "before", "tl": "bago", "hil": "antes"}),
        (("pagkatapos",), "temporal", {"en": "after", "tl": "pagkatapos", "hil": "pagkatapos"}),
        (("kag",), "coordinating", {"en": "and", "tl": "at", "hil": "kag"}),
    ],
    "en": [
        (("even", "though"), "concessive", {"tl": "kahit na", "hil": "bisan pa", "en": "even though"}),
        (("in", "order", "to"), "purpose", {"tl": "upang", "hil": "agud", "en": "in order to"}),
        (("so", "that"), "purpose", {"tl": "upang", "hil": "agud", "en": "so that"}),
        (("because", "of"), "causal_pp", {"tl": "dahil sa", "hil": "bangod sa", "en": "because of"}),
        (("because",), "causal", {"tl": "dahil", "hil": "bangod", "en": "because"}),
        (("although",), "concessive", {"tl": "kahit", "hil": "bisan", "en": "although"}),
        (("if",), "conditional", {"tl": "kung", "hil": "kon", "en": "if"}),
        (("when",), "temporal", {"tl": "kapag", "hil": "kon", "en": "when"}),
        (("while",), "temporal", {"tl": "habang", "hil": "samtang", "en": "while"}),
        (("but",), "adversative", {"tl": "pero", "hil": "pero", "en": "but"}),
        (("however",), "adversative", {"tl": "ngunit", "hil": "apang", "en": "however"}),
        (("therefore",), "result", {"tl": "kaya", "hil": "gani", "en": "therefore"}),
        (("before",), "temporal", {"tl": "bago", "hil": "antes", "en": "before"}),
        (("after",), "temporal", {"tl": "pagkatapos", "hil": "pagkatapos", "en": "after"}),
        (("and",), "coordinating", {"tl": "at", "hil": "kag", "en": "and"}),
    ],
}

_CLAUSE_START_CUES = {
    "ako", "ikaw", "ka", "siya", "tayo", "kami", "kita", "sila",
    "hindi", "indi", "wala", "walang", "huwag", "may", "mayroon",
    "i", "you", "he", "she", "we", "they", "there", "it",
    "ang", "si", "the", "a",
}
_VERB_PREFIX_CUES = (
    "nag", "mag", "naga", "maga", "gin", "gina", "naka", "maka",
    "um", "kum", "sum", "pum", "lum", "bin", "tin", "kin",
)
_ADJ_PREFIX_CUES = ("ma", "ka", "pinaka")
_NEGATORS = {"hindi", "indi", "wala", "walang", "huwag", "not", "never", "no"}
_EXISTENTIALS = {"may", "mayroon", "walang"}
_INTERROGATIVES = {
    "ano", "sino", "sin-o", "saan", "diin", "kailan", "san-o", "bakit", "ngaa", "paano",
    "what", "who", "where", "when", "why", "how",
}
_ANIMATE_HEADS = {
    "bata", "tao", "tawo", "nanay", "iloy", "tatay", "amay", "kaibigan", "abyan",
    "guro", "manunudlo", "estudyante", "doktor", "kapatid", "utod", "kapitbahay",
    "manggagawa", "mamumugon", "manunulat", "lider", "pinuno", "bisita",
    "child", "person", "mother", "father", "friend", "teacher", "student", "doctor", "worker",
}
_EN_PAST_VERBS = {
    "was", "were", "did", "had", "kept", "could", "ate", "drank", "went", "came",
    "wrote", "spoke", "saw", "bought", "gave", "took", "knew", "thought", "made", "ran", "walked", "worked", "studied",
}
_EN_FUTURE_AUX = {"will", "shall", "would"}
_AUSTRO_PRED_ADJS = {
    "basa", "tuyo", "mala", "gutom", "busog", "pagod", "kapoy", "dako", "gamay",
    "namit", "tinlo", "luma", "bago", "bag-o", "pula", "puti", "asul", "dasig", "hinay",
}
_AUSTRO_ENCLITICS = {"na", "pa", "lang", "lamang", "gid", "talaga", "man", "din", "rin", "naman", "gihapon", "gali", "pala", "kuno", "daw", "raw", "ba", "po"}


@dataclass
class ClauseNode:
    tokens: list[str]
    connector_tokens: tuple[str, ...] = ()
    relation: str = "main"          # main | relative | causal | conditional | concessive | temporal | purpose | adversative | coordinating | result
    connector_map: dict[str, str] = field(default_factory=dict)
    leading_comma: bool = False
    clause_kind: str = "declarative"  # declarative | negative | existential | interrogative
    children: list[ClauseNode] = field(default_factory=list)
    relative_linker: str = ""
    tense: str = ""                 # completed | progressive | contemplative | base | ""
    inherited_tense: str = ""
    polarity: str = "affirmative"   # affirmative | negative
    inherited_polarity: str = "affirmative"

    def to_summary(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "relation": self.relation,
            "connector": " ".join(self.connector_tokens),
            "clause_kind": self.clause_kind,
            "tense": self.tense or self.inherited_tense or "base",
            "polarity": self.polarity,
            "tokens": list(self.tokens),
        }
        if self.relative_linker:
            out["relative_linker"] = self.relative_linker
        if self.children:
            out["children"] = [c.to_summary() for c in self.children]
        return out


def _looks_like_predicate_token(tok: str, lang: str) -> bool:
    tl = tok.lower()
    if tl in _NEGATORS or tl in _EXISTENTIALS:
        return True
    if lang in ("tl", "hil"):
        if any(tl.startswith(p) and len(tl) > len(p) + 2 for p in _VERB_PREFIX_CUES):
            return True
        if tl in _AUSTRO_PRED_ADJS:
            return True
        if any(tl.startswith(p) and len(tl) >= len(p) + 3 for p in _ADJ_PREFIX_CUES):
            return True
        if tl in ("gusto", "luyag", "kailangan", "kinahanglan", "alam", "bal-an", "mahal", "palangga"):
            return True
    elif lang == "en":
        if tl in _EN_PAST_VERBS or tl in _EN_FUTURE_AUX or tl in ("is", "are", "am", "can", "should", "do", "does", "has", "have"):
            return True
        if tl.endswith(("ed", "ing")) and len(tl) > 4:
            return True
    return False


def _looks_like_clause(tokens: list[str], lang: str = "tl") -> bool:
    """Return True if `tokens` has enough predicate/clause structure to justify splitting."""
    content = [t for t in tokens if t not in ".,!?;:"]
    if len(content) < 2:
        return False
    first = content[0].lower()
    if first in _CLAUSE_START_CUES or _looks_like_predicate_token(first, lang):
        return True
    for tok in content[:3]:
        tl = tok.lower()
        if tl in _CLAUSE_START_CUES or tl in _NEGATORS or tl in _EXISTENTIALS or _looks_like_predicate_token(tl, lang):
            return True
    return False


def _classify_clause_kind(tokens: list[str]) -> str:
    lows = [t.lower() for t in tokens if t not in ".,!?;:"]
    if not lows:
        return "declarative"
    if "?" in tokens or lows[0] in _INTERROGATIVES or "ba" in lows:
        return "interrogative"
    if (
        lows[0] in _EXISTENTIALS
        or (len(lows) >= 2 and lows[0] == "may" and lows[1] == "ara")
        or (len(lows) >= 2 and lows[0] == "there" and lows[1] in ("is", "are", "was", "were"))
    ):
        return "existential"
    if lows[0] == "wala" and len(lows) >= 2 and lows[1] in ("sang", "sing"):
        return "existential"
    if any(w in _NEGATORS for w in lows[:3]):
        return "negative"
    return "declarative"


def _detect_clause_tense(tokens: list[str], source_lang: str) -> str:
    """Infer overt clause tense/aspect deterministically from verb affixes, auxiliaries, or time adverbs."""
    lows = [t.lower() for t in tokens if t not in ".,!?;:" and not t.startswith("__REL_")]
    if not lows:
        return ""
    if any(w in ("kahapon", "yesterday") for w in lows):
        return "completed"
    if any(w in ("bukas", "bwas", "tomorrow") for w in lows):
        return "contemplative"

    if source_lang == "en":
        for w in lows:
            if w in ("will", "shall", "would"):
                return "contemplative"
            if w in _EN_PAST_VERBS or (w.endswith("ed") and len(w) > 4):
                return "completed"
            if w.endswith("ing") and len(w) > 5:
                return "progressive"
        return ""

    # Tagalog / Hiligaynon overt verbal aspect markers
    for idx, w in enumerate(lows):
        if w == "wala" and idx + 1 < len(lows) and lows[idx + 1] not in ("sang", "sing"):
            return "completed"
        if w.startswith(("naga", "gina", "nakaka")) and len(w) > 5:
            return "progressive"
        if w.startswith(("maga", "mag")) and len(w) > 5:
            return "contemplative"
        if w.startswith(("nag", "gin", "naka")) and len(w) > 5:
            # Check Tagalog CV-reduplication (`nagbabasa`, `nagtatrabaho`) -> progressive
            rest = w[3:].lstrip("-")
            if len(rest) >= 5 and (rest[:2] == rest[2:4] or (rest[0] not in "aeiou" and rest[1] in "aeiou" and rest[2] == rest[0] and rest[3] not in "aeiou" and rest[4] == rest[1])):
                return "progressive"
            return "completed"
        if len(w) > 4 and w[1:3] in ("um", "in"):
            rest = w[0] + w[3:]
            if len(rest) >= 5 and rest[:2] == rest[2:4]:
                return "progressive"
            return "completed"
    return ""


def _detect_clause_polarity(tokens: list[str]) -> str:
    lows = [t.lower() for t in tokens if t not in ".,!?;:" and not t.startswith("__REL_")]
    if any(w in _NEGATORS for w in lows[:3]):
        return "negative"
    return "affirmative"


def _extract_nested_relatives(clause: ClauseNode, source_lang: str, depth: int = 0) -> None:
    """Parse nested `na`/`nga` (or EN `that`/`who`/`which`) relative clauses inside `clause.tokens`."""
    if depth >= 3 or len(clause.tokens) < 4:
        return

    rel_linkers = ("na", "nga") if source_lang in ("tl", "hil") else ("who", "which", "that")
    toks = clause.tokens
    n = len(toks)
    new_tokens: list[str] = []
    i = 0

    while i < n:
        tok = toks[i]
        low = tok.lower()

        is_candidate_linker = low in rel_linkers and i >= 1 and i + 1 < n
        if is_candidate_linker:
            prev_word = toks[i - 1].lower()
            prev2_word = toks[i - 2].lower() if i >= 2 else ""
            nxt_word = toks[i + 1].lower()

            # Guard 1: Don't treat Tagalog aspectual enclitic `na` ("already") as a relative linker!
            # Enclitic `na` follows predicates/verbs/adjectives (`busog na ako`, `kumakain na ako`),
            # whereas relative `na`/`nga` follows a head noun (typically preceded by `ang`/`ng`/`sang`/`sa`/`the`/`a`).
            head_looks_nominal = (
                prev2_word in ("ang", "ng", "sang", "sa", "si", "isang", "isa", "mga", "the", "a", "my", "aking", "akon")
                or prev_word in _ANIMATE_HEADS
            )
            # Guard 2: What follows MUST be a predicate/clause (`nag-`/`gin-`/`wala`/`hindi`/`indi`/`mabug-at gid`/`was`/`kept`),
            # NOT a simple single-word noun modifier (`maganda na bahay`).
            rem = toks[i + 1 :]
            rem_content = [t for t in rem if t not in ".,!?;:"]
            starts_clause = False
            if rem_content:
                first_r = rem_content[0].lower()
                if source_lang in ("tl", "hil"):
                    has_verb_or_neg = (
                        first_r in _NEGATORS
                        or first_r in _EXISTENTIALS
                        or any(first_r.startswith(p) and len(first_r) > len(p) + 2 for p in _VERB_PREFIX_CUES)
                    )
                    has_pred_adj_phrase = (
                        (first_r in _AUSTRO_PRED_ADJS or any(first_r.startswith(p) and len(first_r) >= len(p) + 3 for p in _ADJ_PREFIX_CUES))
                        and len(rem_content) >= 2
                        and (rem_content[1].lower() in _AUSTRO_ENCLITICS or rem_content[1].lower() in ("sa", "ng", "sang", "ang"))
                    )
                    starts_clause = has_verb_or_neg or has_pred_adj_phrase
                else:
                    starts_clause = _looks_like_predicate_token(first_r, "en") or (
                        len(rem_content) >= 2 and first_r in _CLAUSE_START_CUES and _looks_like_predicate_token(rem_content[1].lower(), "en")
                    )

            if head_looks_nominal and starts_clause:
                # Consume tokens belonging to this nested relative clause until the matrix clause resumes
                # (e.g., a second matrix verb or predicate adjective after the relative NP/PP, or end of clause)
                rel_toks: list[str] = []
                j = i + 1
                seen_rel_pred = False
                seen_rel_obl = False
                parent_has_leading_verb = bool(new_tokens) and _looks_like_predicate_token(new_tokens[0], source_lang)
                while j < n:
                    rj = toks[j]
                    rlow = rj.lower()
                    if rj in ".!?;:":
                        break
                    # Stop before outer object marker (`sang`/`ng`) after an oblique PP (`sa merkado`) when parent has a leading verb
                    if seen_rel_pred and seen_rel_obl and parent_has_leading_verb and rlow in ("sang", "ng", "ang"):
                        break
                    # If we've already consumed the relative predicate + at least one argument/enclitic,
                    # check if `rj` starts the parent clause's own main predicate
                    if seen_rel_pred and len(rel_toks) >= 2:
                        prev_rel = rel_toks[-1].lower()
                        in_marker = prev_rel in ("ang", "ng", "sang", "sa", "si", "ni", "kay", "to", "in", "at", "of", "the", "a", "hindi", "indi", "wala", "not")
                        if not in_marker and _looks_like_predicate_token(rlow, source_lang):
                            if prev_rel not in rel_linkers:
                                break
                    if _looks_like_predicate_token(rlow, source_lang):
                        seen_rel_pred = True
                    if rlow in ("sa", "to", "in", "at"):
                        seen_rel_obl = True
                    rel_toks.append(rj)
                    j += 1

                if rel_toks:
                    rel_idx = len(clause.children)
                    en_conn = "who" if (low == "who" or prev_word in _ANIMATE_HEADS) else "that"
                    child = ClauseNode(
                        tokens=rel_toks,
                        connector_tokens=(low,),
                        relation="relative",
                        connector_map={"en": en_conn, "tl": "na", "hil": "nga"},
                        clause_kind=_classify_clause_kind(rel_toks),
                        relative_linker=low,
                    )
                    _extract_nested_relatives(child, source_lang, depth=depth + 1)
                    clause.children.append(child)
                    new_tokens.append(f"__REL_{rel_idx}__")
                    i = j
                    continue

        new_tokens.append(tok)
        i += 1

    clause.tokens = new_tokens


def propagate_clause_features(clauses: list[ClauseNode], source_lang: str) -> None:
    """Compute and propagate tense & polarity cleanly across sibling and nested child clauses."""
    matrix_tense = ""

    def _visit(node: ClauseNode, parent_tense: str, parent_polarity: str) -> None:
        node.tense = _detect_clause_tense(node.tokens, source_lang)
        node.polarity = _detect_clause_polarity(node.tokens)
        node.inherited_tense = node.tense or parent_tense
        # Negation stays scoped to each clause (so a negative relative clause never flips the main clause,
        # and a negative main clause doesn't falsely double-negate a positive sub-clause), while recording parent context.
        node.inherited_polarity = parent_polarity
        eff_tense = node.tense or parent_tense
        for child in node.children:
            _visit(child, eff_tense, node.polarity)

    for cl in clauses:
        cl_tense = _detect_clause_tense(cl.tokens, source_lang)
        if cl_tense and not matrix_tense:
            matrix_tense = cl_tense

    for cl in clauses:
        _visit(cl, matrix_tense, "affirmative")


def segment_clauses(tokens: list[str], source_lang: str) -> list[ClauseNode]:
    """Segment a normalized token list into a hierarchical Clause Segmentation Tree."""
    if not tokens:
        return []
    connectors = _CONNECTORS_BY_LANG.get(source_lang)
    if not connectors:
        root = ClauseNode(tokens=list(tokens), relation="main", clause_kind=_classify_clause_kind(tokens))
        propagate_clause_features([root], source_lang)
        return [root]

    # Strip trailing sentence-end punctuation and reattach to final clause
    trailing_punct: list[str] = []
    work = list(tokens)
    while work and work[-1] in ".!?;:":
        trailing_punct.insert(0, work.pop())

    clauses: list[ClauseNode] = []
    cur_tokens: list[str] = []
    cur_conn: tuple[str, ...] = ()
    cur_rel = "main"
    cur_map: dict[str, str] = {}
    cur_comma = False

    i = 0
    n = len(work)
    while i < n:
        tok = work[i]

        # Comma boundary when preceding clause started with a subordinator (`Kung umulan, hindi ako pupunta`)
        if tok == ",":
            if cur_tokens and cur_rel != "main" and _looks_like_clause(work[i + 1 :], source_lang):
                clauses.append(
                    ClauseNode(
                        tokens=cur_tokens,
                        connector_tokens=cur_conn,
                        relation=cur_rel,
                        connector_map=cur_map,
                        leading_comma=cur_comma,
                        clause_kind=_classify_clause_kind(cur_tokens),
                    )
                )
                cur_tokens = []
                cur_conn = ()
                cur_rel = "main"
                cur_map = {}
                cur_comma = True
                i += 1
                continue
            matched_after = False
            for c_toks, c_rel, c_map in connectors:
                clen = len(c_toks)
                if i + 1 + clen <= n and tuple(work[i + 1 : i + 1 + clen]) == c_toks:
                    if c_rel == "coordinating" and not _looks_like_clause(work[i + 1 + clen :], source_lang):
                        continue
                    if c_toks == ("kay",) and not _looks_like_clause(work[i + 1 + clen :], source_lang):
                        continue
                    if cur_tokens:
                        clauses.append(
                            ClauseNode(
                                tokens=cur_tokens,
                                connector_tokens=cur_conn,
                                relation=cur_rel,
                                connector_map=cur_map,
                                leading_comma=cur_comma,
                                clause_kind=_classify_clause_kind(cur_tokens),
                            )
                        )
                    cur_tokens = []
                    cur_conn = c_toks
                    cur_rel = c_rel
                    cur_map = dict(c_map)
                    cur_comma = True
                    i += 1 + clen
                    matched_after = True
                    break
            if matched_after:
                continue
            cur_tokens.append(tok)
            i += 1
            continue

        # Check multi-word and single-word connectors
        matched_conn = False
        for c_toks, c_rel, c_map in connectors:
            clen = len(c_toks)
            if i + clen <= n and tuple(work[i : i + clen]) == c_toks:
                if c_rel in ("causal_pp", "purpose_pp"):
                    break
                if c_rel == "coordinating":
                    if not cur_tokens or not _looks_like_clause(work[i + clen :], source_lang):
                        break
                # Hiligaynon `kay`: only split as causal "because" when followed by a clause (not personal oblique `kay Maria`)
                if c_toks == ("kay",):
                    if not _looks_like_clause(work[i + clen :], source_lang):
                        break
                if not cur_tokens and not cur_conn:
                    cur_conn = c_toks
                    cur_rel = c_rel
                    cur_map = dict(c_map)
                    i += clen
                    matched_conn = True
                    break
                if cur_tokens:
                    clauses.append(
                        ClauseNode(
                            tokens=cur_tokens,
                            connector_tokens=cur_conn,
                            relation=cur_rel,
                            connector_map=cur_map,
                            leading_comma=cur_comma,
                            clause_kind=_classify_clause_kind(cur_tokens),
                        )
                    )
                    cur_tokens = []
                    cur_conn = c_toks
                    cur_rel = c_rel
                    cur_map = dict(c_map)
                    cur_comma = False
                    i += clen
                    matched_conn = True
                    break
        if matched_conn:
            continue

        cur_tokens.append(tok)
        i += 1

    if cur_tokens or cur_conn:
        clauses.append(
            ClauseNode(
                tokens=cur_tokens + trailing_punct,
                connector_tokens=cur_conn,
                relation=cur_rel,
                connector_map=cur_map,
                leading_comma=cur_comma,
                clause_kind=_classify_clause_kind(cur_tokens + trailing_punct),
            )
        )
    elif clauses and trailing_punct:
        clauses[-1].tokens.extend(trailing_punct)
        clauses[-1].clause_kind = _classify_clause_kind(clauses[-1].tokens)

    # Extract nested `na`/`nga`/`that`/`who`/`which` relative clauses inside every clause
    for cl in clauses:
        _extract_nested_relatives(cl, source_lang)

    # Propagate overt tense & per-clause polarity across the clause tree
    propagate_clause_features(clauses, source_lang)
    return clauses

"""Clause Segmentation Tree for Multi-Clause Filipino (`tl`), Hiligaynon (`hil`), and English (`en`).

100% deterministic, zero AI:
- Segments complex sentences on coordinating and subordinating conjunctions
  and linkers into an ordered tree of `ClauseNode`s so subordinate clauses
  translate, disambiguate, and reorder independently before reassembly.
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
    # Pronouns / negators / existentials / common verb prefixes that signal a new clause after `and`/`at`/`kag`
    "ako", "ikaw", "ka", "siya", "tayo", "kami", "kita", "sila",
    "hindi", "indi", "wala", "walang", "huwag", "may", "mayroon",
    "i", "you", "he", "she", "we", "they", "there", "it",
    "ang", "si", "the", "a",
}
_VERB_PREFIX_CUES = ("nag", "mag", "naga", "maga", "gin", "gina", "naka", "maka", "um", "kum", "sum", "pum", "lum", "bin", "tin", "kin")
_NEGATORS = {"hindi", "indi", "wala", "walang", "huwag", "not", "never", "no"}
_EXISTENTIALS = {"may", "mayroon", "walang"}
_INTERROGATIVES = {"ano", "sino", "sin-o", "saan", "diin", "kailan", "san-o", "bakit", "ngaa", "paano", "what", "who", "where", "when", "why", "how"}


@dataclass
class ClauseNode:
    tokens: list[str]
    connector_tokens: tuple[str, ...] = ()
    relation: str = "main"          # main | causal | conditional | concessive | temporal | purpose | adversative | coordinating | result
    connector_map: dict[str, str] = field(default_factory=dict)
    leading_comma: bool = False
    clause_kind: str = "declarative"  # declarative | negative | existential | interrogative

    def to_summary(self) -> dict[str, Any]:
        return {
            "relation": self.relation,
            "connector": " ".join(self.connector_tokens),
            "clause_kind": self.clause_kind,
            "tokens": list(self.tokens),
        }


def _looks_like_clause(tokens: list[str]) -> bool:
    """Return True if `tokens` has enough predicate/clause structure to justify splitting on `and`/`at`/`kag`."""
    content = [t for t in tokens if t not in ".,!?;:"]
    if len(content) < 2:
        return False
    first = content[0].lower()
    if first in _CLAUSE_START_CUES:
        return True
    if any(first.startswith(p) and len(first) > len(p) + 2 for p in _VERB_PREFIX_CUES):
        return True
    # Also check if any token in the first 3 looks like a conjugated verb, pronoun, negator, or existential
    for tok in content[:3]:
        tl = tok.lower()
        if (
            tl in _CLAUSE_START_CUES
            or tl in _NEGATORS
            or tl in _EXISTENTIALS
            or any(tl.startswith(p) and len(tl) > len(p) + 2 for p in _VERB_PREFIX_CUES)
        ):
            return True
    return False


def _classify_clause_kind(tokens: list[str]) -> str:
    lows = [t.lower() for t in tokens if t not in ".,!?;:"]
    if not lows:
        return "declarative"
    if "?" in tokens or lows[0] in _INTERROGATIVES or "ba" in lows:
        return "interrogative"
    if lows[0] in _EXISTENTIALS or (len(lows) >= 2 and lows[0] == "may" and lows[1] == "ara") or (len(lows) >= 2 and lows[0] == "there" and lows[1] in ("is", "are")):
        return "existential"
    if lows[0] == "wala" and len(lows) >= 2 and lows[1] in ("sang", "sing"):
        return "existential"
    if any(w in _NEGATORS for w in lows[:3]):
        return "negative"
    return "declarative"


def segment_clauses(tokens: list[str], source_lang: str) -> list[ClauseNode]:
    """Segment a normalized token list into an ordered Clause Segmentation Tree."""
    if not tokens:
        return []
    connectors = _CONNECTORS_BY_LANG.get(source_lang)
    if not connectors:
        return [ClauseNode(tokens=list(tokens), relation="main", clause_kind=_classify_clause_kind(tokens))]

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
            if cur_tokens and cur_rel != "main" and _looks_like_clause(work[i + 1 :]):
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
            # Peek if comma immediately precedes a conjunction (`... , pero ...` / `... , dahil ...`)
            matched_after = False
            for c_toks, c_rel, c_map in connectors:
                clen = len(c_toks)
                if i + 1 + clen <= n and tuple(work[i + 1 : i + 1 + clen]) == c_toks:
                    if c_rel == "coordinating" and not _looks_like_clause(work[i + 1 + clen :]):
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
                # Don't split nominal phrases on `at`/`kag`/`and`, or `causal_pp` (`dahil sa` takes NP not clause)
                if c_rel in ("causal_pp", "purpose_pp"):
                    break
                if c_rel == "coordinating":
                    if not cur_tokens or not _looks_like_clause(work[i + clen :]):
                        break
                # At sentence start (e.g. `Kung umulan...` / `Kahit na mahirap...` / `Bisan mabudlay...`)
                if not cur_tokens and not cur_conn:
                    cur_conn = c_toks
                    cur_rel = c_rel
                    cur_map = dict(c_map)
                    i += clen
                    matched_conn = True
                    break
                # Mid-sentence subordinator/coordinator split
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

    return clauses

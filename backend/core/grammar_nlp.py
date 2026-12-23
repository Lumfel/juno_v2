"""Pure-Algorithm Offline NLP Core for Juno Grammar (0 AI, 0 JVM).

Contains two deterministic mathematical engines:
1. `SymSpellIndex`: Broad English word-frequency lexicon + Symmetric Delete
   index + bounded Damerau-Levenshtein scoring so normal prose is never
   false-flagged while real typos rank accurately in sub-millisecond time.
2. `ViterbiPOSTagger`: Deterministic Hidden Markov Model (HMM) with explicit
   log-probability Transition Matrix `T`, Emission Matrix `E`, and
   morphological suffix fallback, decoded via the Viterbi dynamic-programming
   algorithm.
3. POS-backed grammar analyzers:
   - Subject-verb agreement (including across prepositional phrases)
   - Tense consistency across coordinated clauses
   - Comma splices
   - Contextual homophones (`their/there/they're`, `its/it's`, `affect/effect`,
     `your/you're`, `then/than`)
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable

from .dictionary_lexicon import build_seed_dictionary_rows
from .english_vocab import IRREGULAR_LEMMAS, build_english_frequency_dict

# ----------------------------------------------------------------------
# 1. Damerau-Levenshtein & SymSpell Delete-Index
# ----------------------------------------------------------------------


def damerau_levenshtein(a: str, b: str, max_dist: int = 2) -> int:
    """Bounded Optimal String Alignment (Damerau-Levenshtein) edit distance."""
    if abs(len(a) - len(b)) > max_dist:
        return max_dist + 1
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        row_min = max_dist + 1
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            val = min(
                d[i - 1][j] + 1,
                d[i][j - 1] + 1,
                d[i - 1][j - 1] + cost,
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                val = min(val, d[i - 2][j - 2] + 1)
            d[i][j] = val
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
    return d[la][lb]


def _single_deletes(word: str) -> list[str]:
    return [word[:i] + word[i + 1 :] for i in range(len(word))]


class SymSpellIndex:
    """Offline word-frequency lexicon with SymSpell 1-delete + 2-delete candidate lookup."""

    def __init__(self, extra_words: Iterable[str] = ()) -> None:
        freq = build_english_frequency_dict()
        # Augment with English headwords from the offline authoritative dictionary
        for row in build_seed_dictionary_rows():
            if row["lang"] == "en":
                w = row["word"].strip().lower()
                if " " not in w and w.isalpha():
                    freq[w] = max(freq.get(w, 0), 400)
        for w in extra_words:
            wl = w.strip().lower()
            if wl:
                freq[wl] = max(freq.get(wl, 0), 300)

        self.freq: dict[str, int] = freq
        self._deletes: dict[str, list[str]] | None = None

    def _ensure_index(self) -> dict[str, list[str]]:
        if self._deletes is not None:
            return self._deletes
        # Build 1-delete index over high-value words (and all words <= 14 chars).
        # Using 1-delete on both dictionary and query covers edit distance 1 & 2 cleanly
        # (including adjacent transpositions via 1-delete intersection!) in < 15 ms startup.
        idx: dict[str, list[str]] = {}
        for word in self.freq:
            if "'" in word or len(word) < 2 or len(word) > 18:
                continue
            for d1 in _single_deletes(word):
                bucket = idx.get(d1)
                if bucket is None:
                    idx[d1] = [word]
                elif len(bucket) < 16:
                    bucket.append(word)
        self._deletes = idx
        return idx

    def contains(self, word_low: str) -> bool:
        return word_low in self.freq

    def suggest(
        self,
        word_low: str,
        *,
        exclude: set[str] | None = None,
        extra_pool: set[str] | None = None,
        limit: int = 4,
    ) -> list[str]:
        if not word_low or len(word_low) > 28:
            return []
        idx = self._ensure_index()
        candidates: set[str] = set()

        # Direct hit on delete bucket (query is 1 deletion away from dict word)
        for cand in idx.get(word_low, ()):
            candidates.add(cand)

        # 1-delete of query intersects dict words and 1-delete buckets (covers sub/ins/del/transposition <= 2)
        q_d1 = _single_deletes(word_low)
        for d1 in q_d1:
            if d1 in self.freq:
                candidates.add(d1)
            for cand in idx.get(d1, ()):
                candidates.add(cand)
            # 2-delete of query hits direct dict words (query had 2 extra letters)
            if len(d1) >= 3:
                for d2 in _single_deletes(d1):
                    if d2 in self.freq:
                        candidates.add(d2)

        if extra_pool:
            wlen = len(word_low)
            for pw in extra_pool:
                if abs(len(pw) - wlen) <= 2 and "'" not in pw:
                    candidates.add(pw)

        excl = exclude or set()
        scored: list[tuple[int, int, int, str]] = []
        first_ch = word_low[0]
        for cand in candidates:
            if cand == word_low or cand in excl or "'" in cand:
                continue
            dist = damerau_levenshtein(word_low, cand, max_dist=2)
            if dist <= 2:
                same_first = 0 if cand[:1] == first_ch else 1
                f_score = self.freq.get(cand, 100)
                scored.append((dist, same_first, -f_score, cand))

        scored.sort()
        return [c[3] for c in scored[:limit]]


# ----------------------------------------------------------------------
# 2. Deterministic HMM + Viterbi POS-Tagger
# ----------------------------------------------------------------------

POS_TAGS: tuple[str, ...] = (
    "DET",   # the, a, an, this, each, every, my, their
    "PRON",  # I, he, she, it, we, they, you, who
    "NOUN",  # singular / mass noun
    "NNS",   # plural noun
    "VERB",  # base / non-3sg / infinitive / gerund verb
    "VBZ",   # 3rd-person singular present verb (goes, walks, buys)
    "VBD",   # past-tense verb (walked, went, bought)
    "AUX",   # is, are, was, were, have, has, had, will, would, can, could, do, does, did
    "ADJ",   # adjective
    "ADV",   # adverb
    "PREP",  # preposition (of, in, on, to, for, with, by, from, at, under, between)
    "CONJ",  # conjunction (and, but, or, nor, yet, so, because, although, if, when, while)
    "NUM",   # numbers
    "PUNCT", # punctuation
)

# Compact transition log-probabilities T[prev_tag][curr_tag]
_RAW_TRANSITIONS: dict[str, dict[str, float]] = {
    "<START>": {
        "DET": 0.24, "PRON": 0.22, "NOUN": 0.14, "NNS": 0.08, "ADV": 0.09,
        "PREP": 0.07, "CONJ": 0.05, "ADJ": 0.04, "AUX": 0.03, "VERB": 0.02,
        "NUM": 0.02,
    },
    "DET": {"NOUN": 0.44, "ADJ": 0.28, "NNS": 0.18, "ADV": 0.05, "NUM": 0.03, "VERB": 0.01},
    "PRON": {"AUX": 0.28, "VBD": 0.24, "VERB": 0.22, "VBZ": 0.14, "ADV": 0.07, "PREP": 0.02, "PUNCT": 0.02},
    "NOUN": {
        "PREP": 0.22, "AUX": 0.17, "VBD": 0.14, "VBZ": 0.13, "PUNCT": 0.12,
        "CONJ": 0.08, "NOUN": 0.06, "ADV": 0.04, "VERB": 0.02,
    },
    "NNS": {
        "PREP": 0.22, "AUX": 0.18, "VERB": 0.18, "VBD": 0.14, "PUNCT": 0.12,
        "CONJ": 0.08, "ADV": 0.04, "VBZ": 0.02,
    },
    "VERB": {
        "DET": 0.24, "PREP": 0.20, "NOUN": 0.14, "NNS": 0.10, "PRON": 0.10,
        "ADV": 0.10, "ADJ": 0.05, "PUNCT": 0.04, "CONJ": 0.02,
    },
    "VBZ": {
        "DET": 0.24, "PREP": 0.18, "NOUN": 0.15, "NNS": 0.10, "ADV": 0.12,
        "ADJ": 0.08, "PRON": 0.07, "PUNCT": 0.04,
    },
    "VBD": {
        "DET": 0.25, "PREP": 0.20, "NOUN": 0.14, "NNS": 0.10, "ADV": 0.11,
        "PRON": 0.08, "ADJ": 0.06, "PUNCT": 0.04,
    },
    "AUX": {
        "VERB": 0.30, "VBD": 0.16, "ADJ": 0.16, "ADV": 0.14, "DET": 0.10,
        "NOUN": 0.06, "NNS": 0.04, "PREP": 0.03,
    },
    "ADJ": {"NOUN": 0.48, "NNS": 0.26, "ADJ": 0.08, "PUNCT": 0.06, "CONJ": 0.05, "PREP": 0.05},
    "ADV": {"VERB": 0.20, "VBD": 0.16, "ADJ": 0.18, "VBZ": 0.10, "AUX": 0.10, "PREP": 0.08, "PUNCT": 0.06, "NOUN": 0.06, "NNS": 0.04, "PRON": 0.02},
    "PREP": {"DET": 0.40, "NOUN": 0.24, "NNS": 0.14, "PRON": 0.10, "ADJ": 0.07, "NUM": 0.03, "VERB": 0.02},
    "CONJ": {"DET": 0.20, "PRON": 0.20, "NOUN": 0.14, "NNS": 0.10, "VBD": 0.10, "VBZ": 0.09, "VERB": 0.08, "ADJ": 0.05, "ADV": 0.04},
    "NUM": {"NNS": 0.45, "NOUN": 0.25, "PREP": 0.10, "PUNCT": 0.10, "ADJ": 0.08},
    "PUNCT": {"DET": 0.22, "PRON": 0.20, "CONJ": 0.16, "NOUN": 0.12, "NNS": 0.08, "ADV": 0.08, "PREP": 0.07, "ADJ": 0.04, "VERB": 0.02},
}

_DETS = {
    "the", "a", "an", "this", "that", "these", "those", "my", "your", "his", "her", "its",
    "our", "their", "each", "every", "either", "neither", "some", "any", "no", "all",
    "both", "several", "many", "few", "much", "another", "whose",
}
_PRONS = {
    "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them",
    "myself", "yourself", "himself", "herself", "itself", "ourselves", "themselves",
    "everyone", "everybody", "someone", "somebody", "anyone", "anybody", "nobody",
    "nothing", "everything", "something", "who", "whom", "which",
    "i'm", "you're", "he's", "she's", "it's", "we're", "they're",
    "i've", "you've", "we've", "they've", "i'll", "you'll", "he'll", "she'll", "we'll", "they'll",
    "that's", "there's", "what's", "who's",
}
_AUXS = {
    "am", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did",
    "will", "would", "shall", "should", "can", "could", "may", "might", "must",
    "isn't", "aren't", "wasn't", "weren't", "don't", "doesn't", "didn't",
    "won't", "wouldn't", "can't", "couldn't", "shouldn't", "haven't", "hasn't", "hadn't",
}
_PREPS = {
    "of", "in", "on", "at", "to", "for", "with", "by", "from", "into", "onto", "over",
    "under", "beneath", "above", "below", "between", "among", "through", "during",
    "before", "after", "about", "against", "across", "around", "behind", "beside",
    "beyond", "near", "off", "out", "toward", "towards", "upon", "within", "without",
    "throughout", "despite", "regarding", "concerning",
}
_CONJS = {
    "and", "but", "or", "nor", "yet", "so", "because", "although", "though", "while",
    "whereas", "if", "unless", "until", "since", "whether", "than", "when", "whenever",
}
_ADVS = {
    "not", "never", "always", "often", "sometimes", "usually", "seldom", "rarely",
    "very", "too", "so", "quite", "rather", "almost", "already", "still", "just",
    "now", "then", "today", "yesterday", "tomorrow", "soon", "later", "early",
    "here", "there", "everywhere", "nowhere", "again", "back", "away", "together",
    "well", "fast", "hard", "however", "therefore", "moreover", "furthermore", "instead",
}
_COMMON_ADJS = {
    "good", "bad", "great", "small", "big", "large", "long", "short", "high", "low",
    "old", "new", "young", "early", "late", "important", "clear", "easy", "hard",
    "difficult", "possible", "impossible", "true", "false", "ready", "busy", "happy",
    "sad", "angry", "calm", "quiet", "loud", "bright", "dark", "warm", "cold", "hot",
    "clean", "dirty", "heavy", "light", "strong", "weak", "fast", "slow", "wide",
    "narrow", "deep", "shallow", "full", "empty", "open", "closed", "free", "safe",
    "sure", "certain", "exact", "accurate", "effective", "efficient", "simple", "complex",
    "modern", "ancient", "local", "global", "public", "private", "major", "minor",
    "positive", "negative", "direct", "indirect", "immediate", "recent", "final",
    "first", "second", "third", "last", "next", "other", "different", "same", "similar",
    "surprising", "interesting", "helpful", "useful", "beautiful", "wrong", "right",
}
_COMMON_VERBS_BASE = {
    "go", "make", "take", "come", "see", "know", "get", "give", "find", "think",
    "tell", "become", "show", "leave", "feel", "put", "bring", "begin", "keep",
    "hold", "write", "stand", "hear", "let", "mean", "set", "meet", "run", "pay",
    "sit", "speak", "lie", "lead", "read", "grow", "lose", "fall", "send", "build",
    "understand", "draw", "break", "spend", "cut", "rise", "drive", "buy", "wear",
    "choose", "eat", "drink", "sleep", "walk", "talk", "work", "play", "live", "love",
    "like", "want", "need", "use", "try", "ask", "seem", "help", "turn", "start",
    "move", "believe", "happen", "provide", "include", "continue", "change", "watch",
    "follow", "stop", "create", "open", "close", "offer", "remember", "consider",
    "appear", "serve", "die", "expect", "stay", "reach", "remain", "suggest", "raise",
    "pass", "sell", "require", "report", "decide", "pull", "return", "explain", "hope",
    "develop", "carry", "receive", "agree", "support", "produce", "affect", "effect",
    "review", "finish", "arrive", "leave", "publish", "bark", "sing", "cook", "study",
    "learn", "teach", "wait", "listen", "look", "smile", "laugh", "cry", "jump",
}
_IRREGULAR_PAST_VBD = {
    "went", "made", "took", "came", "saw", "knew", "got", "gave", "found", "thought",
    "told", "became", "showed", "left", "felt", "brought", "began", "kept", "held",
    "wrote", "stood", "heard", "meant", "met", "ran", "paid", "sat", "spoke", "led",
    "grew", "lost", "fell", "sent", "built", "understood", "drew", "broke", "spent",
    "rose", "drove", "bought", "wore", "chose", "ate", "drank", "slept", "sang",
    "swam", "flew", "threw", "caught", "taught", "fought", "slept", "won", "forgot",
}
_COMMON_3SG_VBZ = {
    "goes", "makes", "takes", "comes", "sees", "knows", "gets", "gives", "finds",
    "thinks", "tells", "becomes", "shows", "leaves", "feels", "puts", "brings",
    "begins", "keeps", "holds", "writes", "stands", "hears", "lets", "means",
    "sets", "meets", "runs", "pays", "sits", "speaks", "leads", "reads", "grows",
    "loses", "falls", "sends", "builds", "understands", "draws", "breaks", "spends",
    "cuts", "rises", "drives", "buys", "wears", "chooses", "eats", "drinks", "sleeps",
    "walks", "talks", "works", "plays", "lives", "loves", "likes", "wants", "needs",
    "uses", "tries", "asks", "seems", "helps", "turns", "starts", "moves", "believes",
    "happens", "provides", "includes", "continues", "changes", "watches", "follows",
    "stops", "creates", "opens", "closes", "offers", "remembers", "considers",
    "appears", "serves", "expects", "stays", "reaches", "remains", "suggests",
    "raises", "passes", "sells", "requires", "reports", "decides", "pulls", "returns",
    "explains", "hopes", "develops", "carries", "receives", "agrees", "supports",
    "produces", "affects", "reviews", "finishes", "arrives", "publishes", "barks",
    "sings", "cooks", "studies", "learns", "teaches", "waits", "listens", "looks",
    "smiles", "laughs", "cries", "jumps",
}
_SINGULAR_S_NOUNS = {
    "news", "series", "species", "physics", "mathematics", "economics", "politics",
    "ethics", "linguistics", "analysis", "basis", "crisis", "thesis", "focus",
    "status", "campus", "bus", "gas", "glass", "class", "grass", "pass", "mass",
    "boss", "loss", "cross", "dress", "press", "stress", "progress", "process",
    "access", "success", "address", "business", "witness", "darkness", "happiness",
    "kindness", "weakness", "fitness", "illness", "awareness", "lens", "canvas",
    "atlas", "bonus", "chorus", "citrus", "genus", "minus", "plus", "radius", "virus",
}
_IRREGULAR_PLURAL_NOUNS = {
    "people", "children", "men", "women", "feet", "teeth", "mice", "geese", "oxen",
    "criteria", "phenomena", "data", "media", "alumni", "analyses", "crises", "theses",
}
_COMMON_SINGULAR_HEAD_NOUNS = {
    "list", "group", "team", "set", "box", "pair", "pack", "pile", "row", "line",
    "series", "collection", "bundle", "cluster", "batch", "stack", "packet", "book",
    "report", "paper", "quality", "price", "cost", "value", "size", "weight", "length",
    "color", "colour", "taste", "smell", "sound", "result", "outcome", "effect",
    "cause", "reason", "purpose", "goal", "plan", "system", "model", "method",
    "manager", "director", "leader", "teacher", "student", "author", "writer",
    "speaker", "member", "owner", "driver", "player", "dog", "cat", "bird", "car",
    "house", "room", "table", "chair", "window", "door", "building", "machine",
    "engine", "committee", "council", "family", "company", "board", "panel", "jury",
    "class", "audience", "crowd", "fleet", "flock", "herd", "swarm", "each", "one",
    "every", "either", "neither", "nobody", "everyone", "someone", "anyone",
}
# Partitive quantifiers that legitimately take plural verbs (`A number of items are...`, `Most of the books were...`)
_PLURAL_QUANTIFIER_HEADS = {
    "lot", "number", "majority", "minority", "plenty", "most", "some", "all",
    "half", "part", "rest", "couple", "dozen", "hundred", "thousand", "percent",
    "proportion", "handful", "variety", "range", "bunch", "ton", "tons", "lots",
    "both", "several", "many", "few", "none",
}

_TOKEN_SPAN_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+(?:\.\d+)?|[.,;:!?\"'()—–-]")


@dataclass(frozen=True)
class TaggedToken:
    text: str
    lower: str
    tag: str
    start: int
    end: int


class ViterbiPOSTagger:
    """Deterministic HMM + Viterbi POS tagger (Transition Matrix T + Emission Matrix E)."""

    def __init__(self) -> None:
        self.tags = POS_TAGS
        self._floor_log = math.log(1e-4)
        self.transition_log: dict[str, dict[str, float]] = {}
        for prev, dist in _RAW_TRANSITIONS.items():
            self.transition_log[prev] = {
                t: math.log(dist.get(t, 0.002)) for t in self.tags
            }

    def _emission_log(self, token: str, is_first: bool) -> dict[str, float]:
        low = token.lower()
        scores = {t: self._floor_log for t in self.tags}

        if not token[0].isalnum():
            scores["PUNCT"] = math.log(0.99)
            return scores
        if token[0].isdigit():
            scores["NUM"] = math.log(0.95)
            return scores

        # Closed-class & curated emission matrix entries
        matched = False
        if low in _DETS:
            scores["DET"] = math.log(0.82 if low != "that" else 0.45)
            if low == "that":
                scores["CONJ"] = math.log(0.35)
                scores["PRON"] = math.log(0.20)
            if low in ("each", "either", "neither", "all", "both", "some", "any", "many", "few"):
                scores["PRON"] = math.log(0.35)
            matched = True
        if low in _PRONS:
            scores["PRON"] = math.log(0.86)
            matched = True
        if low in _AUXS:
            scores["AUX"] = math.log(0.88)
            matched = True
        if low in _PREPS:
            scores["PREP"] = math.log(0.84)
            if low in ("before", "after", "since", "until"):
                scores["CONJ"] = math.log(0.45)
            matched = True
        if low in _CONJS:
            scores["CONJ"] = max(scores["CONJ"], math.log(0.82))
            matched = True
        if low in _ADVS:
            scores["ADV"] = max(scores["ADV"], math.log(0.75))
            if low in ("fast", "hard", "early", "late", "well"):
                scores["ADJ"] = math.log(0.40)
            matched = True
        if low in _COMMON_ADJS:
            scores["ADJ"] = max(scores["ADJ"], math.log(0.72))
            matched = True
        if low in _IRREGULAR_PAST_VBD:
            scores["VBD"] = math.log(0.86)
            matched = True
        if low in _COMMON_3SG_VBZ:
            scores["VBZ"] = math.log(0.74)
            scores["NNS"] = max(scores["NNS"], math.log(0.24))
            matched = True
        if low in _COMMON_VERBS_BASE:
            scores["VERB"] = max(scores["VERB"], math.log(0.68))
            scores["NOUN"] = max(scores["NOUN"], math.log(0.25))
            matched = True
        if low in _IRREGULAR_PLURAL_NOUNS:
            scores["NNS"] = math.log(0.88)
            matched = True
        if low in _SINGULAR_S_NOUNS or low in _COMMON_SINGULAR_HEAD_NOUNS:
            scores["NOUN"] = max(scores["NOUN"], math.log(0.80))
            matched = True

        # Morphological suffix fallback (handles open-class & unseen words cleanly)
        if not matched:
            if low.endswith("ly") and len(low) > 4:
                scores["ADV"] = math.log(0.78)
                scores["ADJ"] = math.log(0.15)
            elif low.endswith(("tion", "sion", "ment", "ness", "ity", "ship", "hood", "ism", "ist")):
                scores["NOUN"] = math.log(0.84)
            elif low.endswith(("tions", "sions", "ments", "ities", "ships")):
                scores["NNS"] = math.log(0.86)
            elif low.endswith(("ous", "ive", "ful", "less", "able", "ible", "ic", "al", "ary", "ory")) and len(low) > 4:
                scores["ADJ"] = math.log(0.76)
                scores["NOUN"] = math.log(0.16)
            elif low.endswith("ed") and len(low) > 4:
                scores["VBD"] = math.log(0.66)
                scores["ADJ"] = math.log(0.26)
            elif low.endswith("ing") and len(low) > 4:
                scores["VERB"] = math.log(0.62)
                scores["NOUN"] = math.log(0.20)
                scores["ADJ"] = math.log(0.14)
            elif low.endswith("ies") and len(low) > 4:
                scores["NNS"] = math.log(0.55)
                scores["VBZ"] = math.log(0.42)
            elif low.endswith("s") and len(low) > 3 and not low.endswith(("ss", "us", "is", "ous")):
                scores["NNS"] = math.log(0.56)
                scores["VBZ"] = math.log(0.38)
            else:
                scores["NOUN"] = math.log(0.56)
                scores["VERB"] = math.log(0.20)
                scores["ADJ"] = math.log(0.16)
                if token[0].isupper() and not is_first:
                    scores["NOUN"] = math.log(0.82)

        return scores

    def tag_spans(self, tokens: list[tuple[str, int, int]]) -> list[TaggedToken]:
        """Run Viterbi decoding on a sequence of `(surface, start, end)` spans."""
        if not tokens:
            return []

        n = len(tokens)
        dp: list[dict[str, float]] = [{} for _ in range(n)]
        bp: list[dict[str, str]] = [{} for _ in range(n)]

        em0 = self._emission_log(tokens[0][0], is_first=True)
        t0 = self.transition_log["<START>"]
        for tag in self.tags:
            dp[0][tag] = t0[tag] + em0[tag]
            bp[0][tag] = "<START>"

        for i in range(1, n):
            em = self._emission_log(tokens[i][0], is_first=False)
            prev_dp = dp[i - 1]
            for curr in self.tags:
                best_score = -1e18
                best_prev = "NOUN"
                em_c = em[curr]
                for prev in self.tags:
                    sc = prev_dp[prev] + self.transition_log[prev][curr] + em_c
                    if sc > best_score:
                        best_score = sc
                        best_prev = prev
                dp[i][curr] = best_score
                bp[i][curr] = best_prev

        best_last = max(self.tags, key=lambda t: dp[n - 1][t])
        seq = [""] * n
        seq[n - 1] = best_last
        for i in range(n - 1, 0, -1):
            seq[i - 1] = bp[i][seq[i]]

        return [
            TaggedToken(text=tokens[i][0], lower=tokens[i][0].lower(), tag=seq[i], start=tokens[i][1], end=tokens[i][2])
            for i in range(n)
        ]

    def tag_sentence(self, text: str) -> list[TaggedToken]:
        spans = [(m.group(0), m.start(), m.end()) for m in _TOKEN_SPAN_RE.finditer(text)]
        return self.tag_spans(spans)


# ----------------------------------------------------------------------
# 3. POS-Backed Grammar Rules (SVA, Tense Consistency, Comma Splices, Homophones)
# ----------------------------------------------------------------------

_BASE_TO_3SG: dict[str, str] = {
    "go": "goes", "do": "does", "have": "has", "be": "is",
    "try": "tries", "study": "studies", "carry": "carries", "fly": "flies", "cry": "cries",
    "watch": "watches", "wash": "washes", "push": "pushes", "fix": "fixes", "pass": "passes",
    "reach": "reaches", "teach": "teaches", "catch": "catches", "finish": "finishes", "publish": "publishes",
}

_VBZ_TO_PAST: dict[str, str] = {
    "buys": "bought", "goes": "went", "takes": "took", "makes": "made", "comes": "came",
    "sees": "saw", "gives": "gave", "finds": "found", "tells": "told", "writes": "wrote",
    "reads": "read", "eats": "ate", "drinks": "drank", "runs": "ran", "speaks": "spoke",
    "leaves": "left", "feels": "felt", "keeps": "kept", "brings": "brought", "sends": "sent",
    "sits": "sat", "stands": "stood", "loses": "lost", "pays": "paid", "meets": "met",
    "sings": "sang", "drives": "drove", "breaks": "broke", "chooses": "chose", "falls": "fell",
    "grows": "grew", "hears": "heard", "holds": "held", "knows": "knew", "leads": "led",
    "sells": "sold", "spends": "spent", "teaches": "taught", "thinks": "thought", "wins": "won",
}

_PAST_ANCHORS = {"yesterday", "ago", "earlier", "previously"}
_SUBORDINATORS = {
    "if", "when", "whenever", "while", "although", "though", "because", "since",
    "unless", "until", "before", "after", "as", "whereas", "even", "once",
    "where", "wherever", "whether", "provided", "given", "assuming", "considering",
    "regarding", "concerning",
}
_INTRO_PREPOSITIONS = _PREPS | {"during", "amid", "amidst", "throughout", "following", "including", "excluding"}
_NON_POSSESSIVE_THERE_FOLLOWERS = _ADVS | _PREPS | _CONJS | _AUXS | _DETS | _PRONS | {
    "is", "are", "was", "were", "be", "been", "being", "seems", "seemed", "appears", "appeared",
    "exists", "existed", "remains", "remained", "comes", "came", "goes", "went",
}
_LOCATIVE_ONLY_VERBS = {
    "be", "is", "are", "was", "were", "go", "went", "live", "lived", "stay", "stayed",
    "wait", "waited", "stand", "stood", "sit", "sat", "arrive", "arrived", "work", "worked",
    "walk", "walked", "move", "moved", "come", "came", "get", "got", "put", "stop", "stopped",
    "look", "looked", "remain", "remained", "sleep", "slept", "eat", "ate", "meet", "met",
    "head", "headed", "return", "returned", "travel", "traveled", "travelled", "born",
}
_NOMINATIVE_SUBJECTS = {"i", "he", "she", "we", "they", "it", "you"}
_ITS_CONTRACTION_FOLLOWERS = {
    "a", "an", "the", "not", "been", "being", "very", "too", "so", "really", "quite",
    "almost", "already", "still", "just", "important", "clear", "easy", "hard",
    "possible", "impossible", "true", "false", "time", "okay", "ok", "fine", "great",
    "good", "bad", "raining", "snowing", "working", "going", "getting", "coming",
}
_AFFECT_NOUN_TRIGGERS = {
    "the", "an", "a", "this", "that", "positive", "negative", "side", "major",
    "minor", "direct", "indirect", "immediate", "lasting", "strong", "significant",
    "overall", "net", "real", "full", "same", "desired",
}
_EFFECT_VERB_TRIGGERS = {
    "will", "would", "can", "could", "may", "might", "should", "must",
    "to", "not", "never", "does", "did", "directly", "strongly", "negatively", "positively",
}
_EFFECT_LEGIT_OBJECTS = {"change", "changes", "reform", "reforms", "transition", "recovery", "settlement"}


def _to_3sg(base: str) -> str:
    low = base.lower()
    if low in _BASE_TO_3SG:
        return _BASE_TO_3SG[low]
    if low.endswith(("ch", "sh", "s", "x", "z", "o")):
        return low + "es"
    if len(low) >= 3 and low.endswith("y") and low[-2] not in "aeiou":
        return low[:-1] + "ies"
    return low + "s"


def _vbz_to_past(vbz: str) -> str:
    low = vbz.lower()
    if low in _VBZ_TO_PAST:
        return _VBZ_TO_PAST[low]
    # Derive base form from -ies / -es / -s
    if low.endswith("ies") and len(low) > 4:
        return low[:-3] + "ied"
    if low.endswith(("ches", "shes", "xes", "zes", "sses")):
        base = low[:-2]
    elif low.endswith("s"):
        base = low[:-1]
    else:
        base = low
    if base.endswith("e"):
        return base + "d"
    return base + "ed"


def _match_case(src: str, dst: str) -> str:
    if not src or not dst:
        return dst
    if src.isupper() and len(src) > 1:
        return dst.upper()
    if src[0].isupper():
        return dst[0].upper() + dst[1:]
    return dst.lower()


@dataclass(frozen=True)
class PosGrammarHit:
    rule_id: str
    message: str
    start: int
    end: int
    replacements: tuple[str, ...]
    severity: str = "error"


def analyze_pos_grammar(src: str, tagger: ViterbiPOSTagger) -> list[PosGrammarHit]:
    """Run deterministic POS-backed grammar checks across every sentence in `src`."""
    hits: list[PosGrammarHit] = []
    if not src or not src.strip():
        return hits

    # Split into sentence chunks with exact code-point offsets
    sent_bounds: list[tuple[int, int]] = []
    cur = 0
    for m in re.finditer(r"(?<=[.!?])\s+|\n+", src):
        if m.start() > cur:
            sent_bounds.append((cur, m.start()))
        cur = m.end()
    if cur < len(src):
        sent_bounds.append((cur, len(src)))

    for s_start, s_end in sent_bounds:
        chunk = src[s_start:s_end]
        raw_spans = [(m.group(0), s_start + m.start(), s_start + m.end()) for m in _TOKEN_SPAN_RE.finditer(chunk)]
        if len(raw_spans) < 2:
            continue
        toks = tagger.tag_spans(raw_spans)
        n = len(toks)

        # --------------------------------------------------------------
        # A. Subject–Verb Agreement across Prepositional Phrases
        #    e.g., "The list of items are long." -> "is"
        #          "Each of the students were ready." -> "was"
        #          "The results of the experiment was clear." -> "were"
        # --------------------------------------------------------------
        i = 0
        while i < n - 3:
            # Find candidate subject head at sentence/clause start
            if i == 0 or toks[i - 1].lower in (",", ";", "and", "but", "that", "because"):
                j = i
                has_det = False
                if j < n and toks[j].tag == "DET":
                    has_det = True
                    # Standalone singular quantifier pronouns ("Each of...", "Either of...", "Neither of...")
                    if toks[j].lower in ("each", "either", "neither") and j + 1 < n and toks[j + 1].lower == "of":
                        head_idx = j
                        head_is_plural = False
                        j += 1
                    else:
                        j += 1
                        while j < n and toks[j].tag in ("ADV", "ADJ"):
                            j += 1
                        head_idx = j
                        head_is_plural = j < n and toks[j].tag == "NNS"
                        j += 1
                elif toks[j].lower in ("one", "each", "either", "neither", "everyone", "someone", "anyone", "nobody"):
                    head_idx = j
                    head_is_plural = False
                    j += 1
                else:
                    head_idx = j
                    head_is_plural = toks[j].tag == "NNS"
                    j += 1

                if head_idx < n and j < n and toks[j].tag == "PREP":
                    head_low = toks[head_idx].lower
                    head_tag = toks[head_idx].tag
                    # Verify genuine noun / singular-quantifier head, and skip plural partitives (`a lot of`, `most of`)
                    valid_head = (
                        (head_tag in ("NOUN", "NNS") or head_low in ("each", "either", "neither", "one", "everyone", "someone"))
                        and head_low not in _PLURAL_QUANTIFIER_HEADS
                        and not (has_det and toks[i].lower in ("all", "most", "some", "many", "several", "both", "few", "these", "those") and not head_is_plural)
                    )
                    if valid_head:
                        # Walk one or more prepositional phrases: PREP (DET|ADJ|ADV|NUM|NOUN|NNS)+
                        k = j
                        pp_ok = False
                        while k < n and toks[k].tag == "PREP":
                            k += 1
                            obj_tokens = 0
                            while k < n and toks[k].tag in ("DET", "ADJ", "ADV", "NUM", "NOUN", "NNS", "PRON") and toks[k].lower not in ("who", "which", "that"):
                                k += 1
                                obj_tokens += 1
                            if obj_tokens > 0:
                                pp_ok = True
                            else:
                                break

                        if pp_ok and k < n:
                            v_tok = toks[k]
                            v_low = v_tok.lower
                            if not head_is_plural and v_low in ("are", "were", "have", "do"):
                                fix_map = {"are": "is", "were": "was", "have": "has", "do": "does"}
                                repl = _match_case(v_tok.text, fix_map[v_low])
                                hits.append(
                                    PosGrammarHit(
                                        rule_id="pos_sva_pp_singular",
                                        message=f"Subject–verb agreement: singular subject '{toks[head_idx].text}' takes '{repl}'.",
                                        start=v_tok.start,
                                        end=v_tok.end,
                                        replacements=(repl,),
                                    )
                                )
                            elif head_is_plural and v_low in ("is", "was", "has", "does"):
                                fix_map = {"is": "are", "was": "were", "has": "have", "does": "do"}
                                repl = _match_case(v_tok.text, fix_map[v_low])
                                hits.append(
                                    PosGrammarHit(
                                        rule_id="pos_sva_pp_plural",
                                        message=f"Subject–verb agreement: plural subject '{toks[head_idx].text}' takes '{repl}'.",
                                        start=v_tok.start,
                                        end=v_tok.end,
                                        replacements=(repl,),
                                    )
                                )
            i += 1

        # --------------------------------------------------------------
        # B. Direct 3rd-Person Singular Pronoun + Bare Base Verb
        #    e.g., "He go to school." -> "He goes", "She write daily." -> "She writes"
        # --------------------------------------------------------------
        for idx in range(n - 1):
            cur_t = toks[idx]
            nxt_t = toks[idx + 1]
            prev_low = toks[idx - 1].lower if idx > 0 else ""
            if (
                cur_t.lower in ("he", "she", "it")
                and prev_low not in ("does", "did", "will", "would", "can", "could", "may", "might", "should", "must", "let", "help", "made", "make", "saw", "heard", "watched")
                and nxt_t.lower in _COMMON_VERBS_BASE
                and nxt_t.lower not in ("read", "put", "cut", "set", "let", "hit", "hurt", "cost", "shut", "spread", "split", "quit", "bet", "fit", "bid")
                and nxt_t.tag == "VERB"
            ):
                fixed = f"{cur_t.text} {_match_case(nxt_t.text, _to_3sg(nxt_t.lower))}"
                hits.append(
                    PosGrammarHit(
                        rule_id="pos_sva_3sg_verb",
                        message=f"Subject–verb agreement: singular subject '{cur_t.text}' requires '{_to_3sg(nxt_t.lower)}'.",
                        start=cur_t.start,
                        end=nxt_t.end,
                        replacements=(fixed,),
                    )
                )

        # --------------------------------------------------------------
        # C. Tense Consistency across Coordinated Clauses
        #    e.g., "Yesterday she walked to the store and buys milk." -> "bought"
        # --------------------------------------------------------------
        has_past_anchor = any(t.lower in _PAST_ANCHORS for t in toks) or any(
            idx + 1 < n and toks[idx].lower == "last" and toks[idx + 1].lower in ("night", "week", "month", "year", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
            for idx in range(n - 1)
        )
        seen_past_verb = False
        for idx, tok in enumerate(toks):
            if tok.tag == "VBD" or (tok.tag == "AUX" and tok.lower in ("was", "were", "did", "had")):
                seen_past_verb = True
            if (
                seen_past_verb
                and idx >= 2
                and toks[idx - 1].lower in ("and", "then", "but")
                and tok.tag == "VBZ"
                and tok.lower in _COMMON_3SG_VBZ
                and (has_past_anchor or any(t.tag == "VBD" for t in toks[: idx - 1]))
            ):
                past_form = _match_case(tok.text, _vbz_to_past(tok.lower))
                hits.append(
                    PosGrammarHit(
                        rule_id="pos_tense_consistency",
                        message=f"Tense shift: keep past tense ('{past_form}') to match the earlier clause.",
                        start=tok.start,
                        end=tok.end,
                        replacements=(past_form,),
                        severity="warning",
                    )
                )

        # --------------------------------------------------------------
        # D. Comma Splice Detection (refined: ignores introductory prepositional,
        #    participial/gerund, infinitive, and subordinating phrases)
        # --------------------------------------------------------------
        first_tok = toks[0]
        first_word = first_tok.lower
        is_intro_non_clause = (
            first_word in _SUBORDINATORS
            or first_word in _INTRO_PREPOSITIONS
            or first_tok.tag == "PREP"
            or first_word == "to"
            or (first_word.endswith(("ing", "ed")) and len(first_word) > 4)
        )
        if not is_intro_non_clause:
            for idx in range(2, n - 2):
                if toks[idx].text != ",":
                    continue
                nxt = toks[idx + 1]
                after = toks[idx + 2]
                if nxt.lower not in _NOMINATIVE_SUBJECTS:
                    continue
                if after.tag not in ("VBD", "VBZ", "VERB", "AUX"):
                    continue
                left_slice = toks[:idx]
                # Skip if the immediate phrase before the comma is a prepositional/participial/subordinating phrase
                prev_comma = -1
                for j in range(idx - 1, -1, -1):
                    if toks[j].text == ",":
                        prev_comma = j
                        break
                seg = left_slice[prev_comma + 1 :]
                if not seg:
                    continue
                if (
                    seg[0].lower in _SUBORDINATORS
                    or seg[0].lower in _INTRO_PREPOSITIONS
                    or seg[0].tag == "PREP"
                    or seg[0].lower == "to"
                    or (seg[0].lower.endswith(("ing", "ed")) and len(seg[0].lower) > 4)
                ):
                    continue
                # Require a genuine subject followed by a finite verb inside `left_slice`
                # (excluding nouns after DET/PREP, bare `to + VERB`, and standalone `-ing` participles)
                subj_pos = -1
                finite_verb_pos = -1
                for j, lt in enumerate(left_slice):
                    prev_lt = left_slice[j - 1] if j > 0 else None
                    if subj_pos == -1 and lt.tag in ("PRON", "NOUN", "NNS"):
                        if prev_lt is None or prev_lt.tag != "PREP":
                            subj_pos = j
                    if subj_pos != -1 and j > subj_pos:
                        is_finite = (
                            lt.tag in ("VBD", "VBZ", "AUX")
                            or (
                                lt.tag == "VERB"
                                and not lt.lower.endswith("ing")
                                and (prev_lt is None or prev_lt.lower not in ("to",) and prev_lt.tag not in ("DET", "PREP"))
                            )
                        )
                        if is_finite:
                            finite_verb_pos = j
                            break
                if subj_pos != -1 and finite_verb_pos != -1:
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_comma_splice",
                            message="Possible comma splice joining two independent clauses — use a semicolon, period, or conjunction.",
                            start=toks[idx].start,
                            end=nxt.end,
                            replacements=(
                                f"; {nxt.text}",
                                f". {nxt.text[0].upper() + nxt.text[1:] if nxt.lower != 'i' else 'I'}",
                                f", and {nxt.text}",
                            ),
                            severity="warning",
                        )
                    )

        # --------------------------------------------------------------
        # D2. Standalone `Which <verb>` Declarative Sentence Fragment
        #     e.g., "Which helped the team grow." -> "This helped..." / ", which..."
        # --------------------------------------------------------------
        sent_stripped = chunk.rstrip()
        if (
            n >= 2
            and toks[0].lower == "which"
            and not sent_stripped.endswith("?")
            and toks[1].tag in ("VBD", "VBZ", "VERB", "AUX")
        ):
            hits.append(
                PosGrammarHit(
                    rule_id="pos_which_fragment",
                    message="Sentence fragment starting with 'Which' — attach to the previous sentence with a comma or start with 'This'.",
                    start=toks[0].start,
                    end=toks[0].end,
                    replacements=("This", "It"),
                    severity="warning",
                )
            )

        # --------------------------------------------------------------
        # E. Contextual POS-Disambiguated Homophones
        # --------------------------------------------------------------
        for idx, tok in enumerate(toks):
            low = tok.lower
            prev = toks[idx - 1] if idx > 0 else None
            nxt = toks[idx + 1] if idx + 1 < n else None
            nxt2 = toks[idx + 2] if idx + 2 < n else None

            # 1. `its` vs `it's`
            if low == "its" and nxt is not None:
                if nxt.lower in _ITS_CONTRACTION_FOLLOWERS or (nxt.lower.endswith("ing") and nxt.tag == "VERB"):
                    repl = _match_case(tok.text, "it's")
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_homophone_its",
                            message="Use the contraction \"it's\" ('it is' / 'it has') here.",
                            start=tok.start,
                            end=tok.end,
                            replacements=(repl,),
                        )
                    )
            elif low == "it's" and prev is not None and nxt is not None:
                if (
                    prev.tag in ("VERB", "VBD", "VBZ", "PREP")
                    and nxt.lower not in _ITS_CONTRACTION_FOLLOWERS
                    and (
                        (nxt.tag in ("NOUN", "NNS") and (nxt2 is None or nxt2.tag in ("PUNCT", "PREP", "CONJ")))
                        or (nxt.tag == "ADJ" and nxt2 is not None and nxt2.tag in ("NOUN", "NNS"))
                        or (nxt.lower not in _COMMON_VERBS_BASE and nxt.lower not in _ADVS and (nxt2 is None or nxt2.tag == "PUNCT"))
                    )
                ):
                    repl = _match_case(tok.text, "its")
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_homophone_it_is",
                            message="Use possessive 'its' (without an apostrophe) before a noun.",
                            start=tok.start,
                            end=tok.end,
                            replacements=(repl,),
                        )
                    )

            # 2. `their` / `there` / `they're`
            if low == "their" and nxt is not None:
                if nxt.lower in ("going", "coming", "working", "trying", "waiting", "looking", "running", "planning") or nxt.lower in ("not", "very", "always", "already"):
                    repl = _match_case(tok.text, "they're")
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_homophone_their_theyre",
                            message="Use the contraction \"they're\" ('they are') here.",
                            start=tok.start,
                            end=tok.end,
                            replacements=(repl,),
                        )
                    )
            elif low == "they're" and nxt is not None and nxt2 is not None:
                if nxt.tag in ("NOUN", "NNS") and nxt2.tag in ("AUX", "VBD", "VBZ", "VERB"):
                    repl = _match_case(tok.text, "their")
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_homophone_theyre_their",
                            message="Use possessive 'their' before a noun.",
                            start=tok.start,
                            end=tok.end,
                            replacements=(repl,),
                        )
                    )
            elif low == "there" and nxt is not None:
                # Possessive `their <noun>` mistaken as `there <noun>`
                # Covers sentence-initial ("There portfolio grew"), after prepositions ("in there workspace"),
                # after conjunctions ("and there team"), and after transitive verbs ("shared there ideas").
                prev_ok = (
                    prev is None
                    or prev.tag in ("PREP", "CONJ")
                    or (prev.tag in ("VERB", "VBD", "VBZ") and prev.lower not in _LOCATIVE_ONLY_VERBS)
                )
                nxt_is_noun_phrase = (
                    nxt.lower not in _NON_POSSESSIVE_THERE_FOLLOWERS
                    and nxt.text[0].isalpha()
                    and (
                        (
                            nxt.tag in ("NOUN", "NNS")
                            and nxt.lower not in _COMMON_VERBS_BASE
                            and nxt.lower not in _COMMON_3SG_VBZ
                        )
                        or (
                            nxt.tag == "VERB"
                            and nxt.lower not in _COMMON_VERBS_BASE
                            and nxt.lower not in _IRREGULAR_PAST_VBD
                            and not nxt.lower.endswith(("ed", "ing"))
                        )
                        or (nxt.tag == "ADJ" and nxt2 is not None and nxt2.tag in ("NOUN", "NNS"))
                    )
                )
                # Guard against existential / locative idioms ("over there", "from there", "up there", "out there")
                locative_prep_guard = prev is not None and prev.lower in ("over", "from", "up", "down", "out") and (
                    nxt2 is None or nxt.tag not in ("NOUN", "NNS")
                )
                if prev_ok and nxt_is_noun_phrase and not locative_prep_guard:
                    repl = _match_case(tok.text, "their")
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_homophone_there_their",
                            message="Use possessive 'their' before a noun.",
                            start=tok.start,
                            end=tok.end,
                            replacements=(repl,),
                        )
                    )

            # 3. `your` vs `you're`
            if low == "your" and nxt is not None:
                if nxt.lower in ("going", "coming", "working", "trying", "waiting", "looking", "welcome", "right", "wrong", "sure", "ready"):
                    if not (nxt.lower == "right" and nxt2 is not None and nxt2.tag in ("NOUN", "NNS", "PREP")):
                        repl = _match_case(tok.text, "you're")
                        hits.append(
                            PosGrammarHit(
                                rule_id="pos_homophone_your_youre",
                                message="Use the contraction \"you're\" ('you are') here.",
                                start=tok.start,
                                end=tok.end,
                                replacements=(repl,),
                            )
                        )
            elif low == "you're" and nxt is not None and nxt2 is not None:
                if nxt.tag in ("NOUN", "NNS") and nxt2.tag in ("AUX", "VBD", "VBZ", "VERB"):
                    repl = _match_case(tok.text, "your")
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_homophone_youre_your",
                            message="Use possessive 'your' before a noun.",
                            start=tok.start,
                            end=tok.end,
                            replacements=(repl,),
                        )
                    )

            # 4. `affect` (verb) vs `effect` (noun)
            if low == "affect" and prev is not None and prev.lower in _AFFECT_NOUN_TRIGGERS:
                repl = _match_case(tok.text, "effect")
                hits.append(
                    PosGrammarHit(
                        rule_id="pos_homophone_affect_effect",
                        message="Use the noun 'effect' (result/outcome) instead of verb 'affect'.",
                        start=tok.start,
                        end=tok.end,
                        replacements=(repl,),
                    )
                )
            elif low == "effect" and prev is not None and prev.lower in _EFFECT_VERB_TRIGGERS:
                if nxt is None or nxt.lower not in _EFFECT_LEGIT_OBJECTS:
                    repl = _match_case(tok.text, "affect")
                    hits.append(
                        PosGrammarHit(
                            rule_id="pos_homophone_effect_affect",
                            message="Use the verb 'affect' (influence) instead of noun 'effect'.",
                            start=tok.start,
                            end=tok.end,
                            replacements=(repl,),
                        )
                    )

            # 5. `more/less + ADJ/ADV + then` -> `than`
            if low == "then" and idx >= 2 and toks[idx - 2].lower in ("more", "less") and toks[idx - 1].tag in ("ADJ", "ADV"):
                repl = _match_case(tok.text, "than")
                hits.append(
                    PosGrammarHit(
                        rule_id="pos_homophone_then_than",
                        message="Use 'than' for comparisons.",
                        start=tok.start,
                        end=tok.end,
                        replacements=(repl,),
                    )
                )

    return hits

"""Pure-Algorithm Japanese Tokenizer, SOV <-> SVO Transfer, Particle Mapper & Hepburn Romaji.

Strictly 100% algorithmic (ZERO AI, ZERO MeCab/JVM/external binary dependencies):
- Longest-match lexicon + particle segmentation for mixed Kanji/Hiragana/Katakana text.
- Polite/plain verb inflection analyzer & realizer (`-masu`, `-mashita`, `-te imasu`, dictionary form).
- Particle mapping (`は`/`が` topic/subject, `を` object, `に`/`で` location/goal, `の` possessive, `と` and, `か` question).
- Built-in Hepburn Romaji converter for Hiragana/Katakana + lexicon `ja_romaji` for Kanji entries.
"""

from __future__ import annotations

import re
from typing import Any

# Japanese particles with grammatical roles
JA_PARTICLES: dict[str, str] = {
    "は": "topic",
    "が": "subject",
    "を": "object",
    "に": "to",
    "で": "in",
    "へ": "to",
    "の": "of",
    "と": "and",
    "も": "also",
    "か": "question",
}

JA_PUNCT = set("。、！？,.!?;:「」")

# Polite / progressive / negative verb realization table for common dictionary verbs
_JA_VERB_POLITE: dict[str, dict[str, str]] = {
    "食べる": {"base": "食べます", "progressive": "食べています", "completed": "食べました", "contemplative": "食べます", "negative": "食べません", "completed_negative": "食べませんでした"},
    "飲む": {"base": "飲みます", "progressive": "飲んでいます", "completed": "飲みました", "contemplative": "飲みます", "negative": "飲みません", "completed_negative": "飲みませんでした"},
    "寝る": {"base": "寝ます", "progressive": "寝ています", "completed": "寝ました", "contemplative": "寝ます", "negative": "寝ません", "completed_negative": "寝ませんでした"},
    "起きる": {"base": "起きます", "progressive": "起きています", "completed": "起きました", "contemplative": "起きます", "negative": "起きません", "completed_negative": "起きませんでした"},
    "歩く": {"base": "歩きます", "progressive": "歩いています", "completed": "歩きました", "contemplative": "歩きます", "negative": "歩きません", "completed_negative": "歩きませんでした"},
    "走る": {"base": "走ります", "progressive": "走っています", "completed": "走りました", "contemplative": "走ります", "negative": "走りません", "completed_negative": "走りませんでした"},
    "行く": {"base": "行きます", "progressive": "行っています", "completed": "行きました", "contemplative": "行きます", "negative": "行きません", "completed_negative": "行きませんでした"},
    "来る": {"base": "来ます", "progressive": "来ています", "completed": "来ました", "contemplative": "来ます", "negative": "来ません", "completed_negative": "来ませんでした"},
    "読む": {"base": "読みます", "progressive": "読んでいます", "completed": "読みました", "contemplative": "読みます", "negative": "読みません", "completed_negative": "読みませんでした"},
    "書く": {"base": "書きます", "progressive": "書いています", "completed": "書きました", "contemplative": "書きます", "negative": "書きません", "completed_negative": "書きませんでした"},
    "話す": {"base": "話します", "progressive": "話しています", "completed": "話しました", "contemplative": "話します", "negative": "話しません", "completed_negative": "話しませんでした"},
    "聞く": {"base": "聞きます", "progressive": "聞いています", "completed": "聞きました", "contemplative": "聞きます", "negative": "聞きません", "completed_negative": "聞きませんでした"},
    "見る": {"base": "見ます", "progressive": "見ています", "completed": "見ました", "contemplative": "見ます", "negative": "見ません", "completed_negative": "見ませんでした"},
    "働く": {"base": "働きます", "progressive": "働いています", "completed": "働きました", "contemplative": "働きます", "negative": "働きません", "completed_negative": "働きませんでした"},
    "勉強する": {"base": "勉強します", "progressive": "勉強しています", "completed": "勉強しました", "contemplative": "勉強します", "negative": "勉強しません", "completed_negative": "勉強しませんでした"},
    "助ける": {"base": "助けます", "progressive": "助けています", "completed": "助けました", "contemplative": "助けます", "negative": "助けません", "completed_negative": "助けませんでした"},
    "買う": {"base": "買います", "progressive": "買っています", "completed": "買いました", "contemplative": "買います", "negative": "買いません", "completed_negative": "買いませんでした"},
    "料理する": {"base": "料理します", "progressive": "料理しています", "completed": "料理しました", "contemplative": "料理します", "negative": "料理しません", "completed_negative": "料理しませんでした"},
    "あげる": {"base": "あげます", "progressive": "あげています", "completed": "あげました", "contemplative": "あげます", "negative": "あげません", "completed_negative": "あげませんでした"},
    "取る": {"base": "取ります", "progressive": "取っています", "completed": "取りました", "contemplative": "取ります", "negative": "取りません", "completed_negative": "取りませんでした"},
    "待つ": {"base": "待ちます", "progressive": "待っています", "completed": "待ちました", "contemplative": "待ちます", "negative": "待ちません", "completed_negative": "待ちませんでした"},
    "休む": {"base": "休みます", "progressive": "休んでいます", "completed": "休みました", "contemplative": "休みます", "negative": "休みません", "completed_negative": "休みませんでした"},
    "微笑む": {"base": "微笑みます", "progressive": "微笑んでいます", "completed": "微笑みました", "contemplative": "微笑みます", "negative": "微笑みません", "completed_negative": "微笑みませんでした"},
    "愛する": {"base": "愛します", "progressive": "愛しています", "completed": "愛しました", "contemplative": "愛します", "negative": "愛しません", "completed_negative": "愛しませんでした"},
    "知る": {"base": "知ります", "progressive": "知っています", "completed": "知りました", "contemplative": "知ります", "negative": "知りません", "completed_negative": "知りませんでした"},
    "考える": {"base": "考えます", "progressive": "考えています", "completed": "考えました", "contemplative": "考えます", "negative": "考えません", "completed_negative": "考えませんでした"},
    "作る": {"base": "作ります", "progressive": "作っています", "completed": "作りました", "contemplative": "作ります", "negative": "作りません", "completed_negative": "作りませんでした"},
    "持つ": {"base": "持ちます", "progressive": "持っています", "completed": "持ちました", "contemplative": "持ちます", "negative": "持ちません", "completed_negative": "持ちませんでした"},
    "住む": {"base": "住みます", "progressive": "住んでいます", "completed": "住みました", "contemplative": "住みます", "negative": "住みません", "completed_negative": "住みませんでした"},
    "学ぶ": {"base": "学びます", "progressive": "学んでいます", "completed": "学びました", "contemplative": "学びます", "negative": "学びません", "completed_negative": "学びませんでした"},
}

_JA_PLAIN_NEG_TO_VERB: dict[str, str] = {
    "食べない": "食べる",
    "飲まない": "飲む",
    "寝ない": "寝る",
    "起きない": "起きる",
    "歩かない": "歩く",
    "走らない": "走る",
    "行かない": "行く",
    "来ない": "来る",
    "読まない": "読む",
    "書かない": "書く",
    "話さない": "話す",
    "聞かない": "聞く",
    "見ない": "見る",
    "働かない": "働く",
    "勉強しない": "勉強する",
    "助けない": "助ける",
    "買わない": "買う",
    "料理しない": "料理する",
    "あげない": "あげる",
    "取らない": "取る",
    "待たない": "待つ",
    "休まない": "休む",
    "愛さない": "愛する",
    "知らない": "知る",
    "考えない": "考える",
    "作らない": "作る",
    "持たない": "持つ",
    "住まない": "住む",
    "学ばない": "学ぶ",
}

_JA_VERB_ROMAJI: dict[str, dict[str, str]] = {
    "食べる": {"base": "tabemasu", "progressive": "tabete imasu", "completed": "tabemashita", "contemplative": "tabemasu"},
    "飲む": {"base": "nomimasu", "progressive": "nonde imasu", "completed": "nomimashita", "contemplative": "nomimasu"},
    "寝る": {"base": "nemasu", "progressive": "nete imasu", "completed": "nemashita", "contemplative": "nemasu"},
    "起きる": {"base": "okimasu", "progressive": "okite imasu", "completed": "okimashita", "contemplative": "okimasu"},
    "歩く": {"base": "arukimasu", "progressive": "aruite imasu", "completed": "arukimashita", "contemplative": "arukimasu"},
    "走る": {"base": "hashirimasu", "progressive": "hashitte imasu", "completed": "hashirimashita", "contemplative": "hashirimasu"},
    "行く": {"base": "ikimasu", "progressive": "itte imasu", "completed": "ikimashita", "contemplative": "ikimasu"},
    "来る": {"base": "kimasu", "progressive": "kite imasu", "completed": "kimashita", "contemplative": "kimasu"},
    "読む": {"base": "yomimasu", "progressive": "yonde imasu", "completed": "yomimashita", "contemplative": "yomimasu"},
    "書く": {"base": "kakimasu", "progressive": "kaite imasu", "completed": "kakimashita", "contemplative": "kakimasu"},
    "話す": {"base": "hanashimasu", "progressive": "hanashite imasu", "completed": "hanashimashita", "contemplative": "hanashimasu"},
    "聞く": {"base": "kikimasu", "progressive": "kiite imasu", "completed": "kikimashita", "contemplative": "kikimasu"},
    "見る": {"base": "mimasu", "progressive": "mite imasu", "completed": "mimashita", "contemplative": "mimasu"},
    "働く": {"base": "hatarakimasu", "progressive": "hataraite imasu", "completed": "hatarakimashita", "contemplative": "hatarakimasu"},
    "勉強する": {"base": "benkyou shimasu", "progressive": "benkyou shite imasu", "completed": "benkyou shimashita", "contemplative": "benkyou shimasu"},
    "助ける": {"base": "tasukemasu", "progressive": "tasukete imasu", "completed": "tasukemashita", "contemplative": "tasukemasu"},
    "買う": {"base": "kaimasu", "progressive": "katte imasu", "completed": "kaimashita", "contemplative": "kaimasu"},
    "料理する": {"base": "ryouri shimasu", "progressive": "ryouri shite imasu", "completed": "ryouri shimashita", "contemplative": "ryouri shimasu"},
    "あげる": {"base": "agemasu", "progressive": "agete imasu", "completed": "agemashita", "contemplative": "agemasu"},
    "取る": {"base": "torimasu", "progressive": "totte imasu", "completed": "torimashita", "contemplative": "torimasu"},
    "待つ": {"base": "machimasu", "progressive": "matte imasu", "completed": "machimashita", "contemplative": "machimasu"},
    "休む": {"base": "yasumimasu", "progressive": "yasunde imasu", "completed": "yasumimashita", "contemplative": "yasumimasu"},
    "微笑む": {"base": "hohoemimasu", "progressive": "hohoende imasu", "completed": "hohoemimashita", "contemplative": "hohoemimasu"},
    "愛する": {"base": "aishimasu", "progressive": "aishite imasu", "completed": "aishimashita", "contemplative": "aishimasu"},
    "知る": {"base": "shirimasu", "progressive": "shitte imasu", "completed": "shirimashita", "contemplative": "shirimasu"},
    "考える": {"base": "kangaemasu", "progressive": "kangaete imasu", "completed": "kangaemashita", "contemplative": "kangaemasu"},
    "作る": {"base": "tsukurimasu", "progressive": "tsukutte imasu", "completed": "tsukurimashita", "contemplative": "tsukurimasu"},
    "持つ": {"base": "mochimasu", "progressive": "motte imasu", "completed": "mochimashita", "contemplative": "mochimasu"},
    "住む": {"base": "sumimasu", "progressive": "sunde imasu", "completed": "sumimashita", "contemplative": "sumimasu"},
    "学ぶ": {"base": "manabimasu", "progressive": "manande imasu", "completed": "manabimashita", "contemplative": "manabimasu"},
}

# Build reverse map from conjugated surface -> (dictionary_lemma, aspect, affix_label)
_JA_SURFACE_TO_VERB: dict[str, tuple[str, str, str]] = {}
for _dict_form, _forms in _JA_VERB_POLITE.items():
    for _asp, _surf in _forms.items():
        if _asp == "contemplative":
            continue
        _tag = (
            "-te imasu"
            if _asp == "progressive"
            else (
                "-mashita"
                if _asp == "completed"
                else (
                    "-masen"
                    if _asp == "negative"
                    else ("-masen deshita" if _asp == "completed_negative" else "-masu")
                )
            )
        )
        _JA_SURFACE_TO_VERB[_surf] = (_dict_form, _asp, _tag)
for _neg_surf, _dict_form in _JA_PLAIN_NEG_TO_VERB.items():
    _JA_SURFACE_TO_VERB[_neg_surf] = (_dict_form, "negative", "-nai")

# Hiragana & Katakana -> Hepburn Romaji tables
_KANA_DIGRAPHS: dict[str, str] = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo",
    "しゃ": "sha", "しゅ": "shu", "しょ": "sho",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho",
    "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo",
    "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo",
    "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo",
    "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo",
    "ゔぁ": "va", "ゔぃ": "vi", "ゔぇ": "ve", "ゔぉ": "vo",
    "ふぁ": "fa", "ふぃ": "fi", "ふぇ": "fe", "ふぉ": "fo",
    "てぃ": "ti", "でぃ": "di", "うぃ": "wi", "うぇ": "we",
}

_KANA_SINGLE: dict[str, str] = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "を": "o", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ゔ": "vu",
    "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
    "ー": "-",
}

_PARTICLE_ROMAJI: dict[str, str] = {
    "は": "wa",
    "が": "ga",
    "を": "o",
    "に": "ni",
    "で": "de",
    "へ": "e",
    "の": "no",
    "と": "to",
    "も": "mo",
    "か": "ka",
}


def _katakana_to_hiragana(text: str) -> str:
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:
            out.append(chr(code - 0x60))
        else:
            out.append(ch)
    return "".join(out)


def kana_to_romaji(text: str) -> str:
    """Convert Hiragana/Katakana strings to Hepburn Romaji deterministically."""
    if text in _PARTICLE_ROMAJI:
        return _PARTICLE_ROMAJI[text]
    hira = _katakana_to_hiragana(text)
    out: list[str] = []
    i = 0
    n = len(hira)
    while i < n:
        ch = hira[i]
        # Small tsu (geminate consonant; suppress trailing/unmatched っ instead of leaking raw kana)
        if ch == "っ":
            if i + 1 < n:
                nxt = hira[i + 1 : i + 3]
                rom = _KANA_DIGRAPHS.get(nxt) or _KANA_SINGLE.get(hira[i + 1], "")
                if rom:
                    out.append(rom[0])
            i += 1
            continue
        if ch == "ー" and out:
            last = out[-1]
            if last and last[-1] in "aeiou":
                out.append(last[-1])
            i += 1
            continue
        if i + 1 < n and hira[i : i + 2] in _KANA_DIGRAPHS:
            out.append(_KANA_DIGRAPHS[hira[i : i + 2]])
            i += 2
            continue
        if ch in _KANA_SINGLE:
            out.append(_KANA_SINGLE[ch])
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _char_script(ch: str) -> str:
    code = ord(ch)
    if 0x4E00 <= code <= 0x9FFF:
        return "kanji"
    if 0x3040 <= code <= 0x309F:
        return "hira"
    if 0x30A0 <= code <= 0x30FF:
        return "kata"
    if ch.isdigit():
        return "digit"
    if ch.isascii() and (ch.isalpha() or ch in ("'", "-")):
        return "latin"
    if ch in JA_PUNCT:
        return "punct"
    if ch.isspace():
        return "space"
    return "other"


_JA_UNKNOWN_MARKER_RE = re.compile(r"[^\s。、！？,.!?;:「」]+\[\?\]")


def tokenize_japanese(text: str, known_vocab: set[str]) -> list[str]:
    """Longest-match dictionary + conjugated-verb + particle + script-run tokenizer for Japanese."""
    vocab = set(known_vocab) | set(_JA_SURFACE_TO_VERB.keys()) | set(_JA_VERB_POLITE.keys())
    max_len = max((len(w) for w in vocab), default=1)
    tokens: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        # Preserve atomic `word[?]` unknown markers cleanly across pivot legs
        m_unk = _JA_UNKNOWN_MARKER_RE.match(text, i)
        if m_unk:
            tokens.append(m_unk.group(0))
            i = m_unk.end()
            continue
        if ch in JA_PUNCT:
            tokens.append(ch)
            i += 1
            continue

        # 1. Longest match in Japanese lexicon + conjugated verbs
        matched = ""
        upper = min(n, i + max_len)
        for end in range(upper, i, -1):
            sub = text[i:end]
            if sub in vocab:
                matched = sub
                break
        if matched:
            tokens.append(matched)
            i += len(matched)
            continue

        # 2. Single-character particle boundary
        if ch in JA_PARTICLES:
            tokens.append(ch)
            i += 1
            continue

        # 3. Fallback: group contiguous characters of the same script (stopping before particles/vocab, incl. 1-char kanji)
        script = _char_script(ch)
        j = i + 1
        while j < n:
            nxt = text[j]
            if nxt.isspace() or nxt in JA_PUNCT or nxt in JA_PARTICLES:
                break
            if _JA_UNKNOWN_MARKER_RE.match(text, j):
                break
            if _char_script(nxt) != script:
                break
            # Stop if any known word (including 1-character kanji like 水/本/猫) starts at `j`
            if any(text[j : min(n, j + L)] in vocab for L in range(min(max_len, n - j), 0, -1)):
                break
            j += 1
        tokens.append(text[i:j])
        i = j

    return tokens


def analyze_japanese_word(
    word: str,
    lookup_fn: Any,
) -> tuple[str, list[str], str, dict[str, Any] | None]:
    """Analyze a Japanese token (particle, conjugated verb, or dictionary word)."""
    # Exact lexicon lookup first
    direct = lookup_fn("ja", word)
    if direct is not None:
        return word, [], "base", direct

    # Known conjugated polite/progressive/past verb forms
    if word in _JA_SURFACE_TO_VERB:
        lemma, asp, tag = _JA_SURFACE_TO_VERB[word]
        hit = lookup_fn("ja", lemma)
        if hit is not None:
            return lemma, [tag], asp, hit

    # Generic polite/negative suffixes (-ませんでした, -ています, -ました, -ません, -ます, -ない)
    for suf, asp, tag in (
        ("ませんでした", "completed_negative", "-masen deshita"),
        ("ています", "progressive", "-te imasu"),
        ("ました", "completed", "-mashita"),
        ("ません", "negative", "-masen"),
        ("ます", "base", "-masu"),
        ("ない", "negative", "-nai"),
    ):
        if word.endswith(suf) and len(word) > len(suf):
            stem = word[: -len(suf)]
            for cand in (stem + "る", stem + "う", stem + "く", stem + "む", stem + "す"):
                hit = lookup_fn("ja", cand)
                if hit is not None and hit.get("pos") == "verb":
                    return cand, [tag], asp, hit

    # Also allow Romaji input lookup (e.g. "gohan", "taberu")
    if re.fullmatch(r"[A-Za-z -]+", word):
        rom_hit = lookup_fn("ja_romaji", word.lower())
        if rom_hit is not None:
            return str(rom_hit["ja"]), ["[romaji]"], "base", rom_hit

    return word, [], "base", None


def realize_japanese_verb(lemma: str, aspect: str, fallback_romaji: str = "") -> tuple[str, str]:
    """Return `(japanese_surface, romaji_surface)` for a Japanese verb + aspect."""
    if lemma in _JA_VERB_POLITE:
        ja_surf = _JA_VERB_POLITE[lemma].get(aspect, _JA_VERB_POLITE[lemma]["base"])
        if aspect in ("negative", "completed_negative"):
            base_rom = _JA_VERB_ROMAJI[lemma]["base"]
            if base_rom.endswith("masu"):
                rom_surf = base_rom[:-4] + ("masen" if aspect == "negative" else "masen deshita")
            else:
                rom_surf = kana_to_romaji(ja_surf)
        else:
            rom_surf = _JA_VERB_ROMAJI[lemma].get(aspect, _JA_VERB_ROMAJI[lemma]["base"])
        return ja_surf, rom_surf
    # Fallback regular ichidan/suru polite realization
    if lemma.endswith("する"):
        base_ja = lemma[:-2]
        base_rom = fallback_romaji[:-4].strip() if fallback_romaji.endswith("suru") else kana_to_romaji(base_ja)
        if aspect == "progressive":
            return f"{base_ja}しています", f"{base_rom} shite imasu".strip()
        if aspect == "completed":
            return f"{base_ja}しました", f"{base_rom} shimashita".strip()
        return f"{base_ja}します", f"{base_rom} shimasu".strip()
    return lemma, fallback_romaji or kana_to_romaji(lemma)

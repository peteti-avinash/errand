"""Whether a text in an Indian language is written properly. Some models cannot: they put Kannada, Latin or even Japanese letters in the middle of Telugu words."""
import re
import unicodedata

_INDIC = {"Hindi": (0x900, 0x97F), "Bengali": (0x980, 0x9FF), "Punjabi": (0xA00, 0xA7F), "Gujarati": (0xA80, 0xAFF), "Odia": (0xB00, 0xB7F), "Tamil": (0xB80, 0xBFF), "Telugu": (0xC00, 0xC7F), "Kannada": (0xC80, 0xCFF), "Malayalam": (0xD00, 0xD7F)}


def _script(c: str) -> str:
    n = ord(c)
    if n in (0x964, 0x965, 0x200C, 0x200D) or unicodedata.category(c)[0] not in "LM":  # a full stop that all of them share, and signs that only join letters
        return ""
    return next((k for k, (a, b) in _INDIC.items() if a <= n <= b), "Latin" if n < 0x250 else "other")


_LANGS = r"(?:hindi|telugu|tamil|kannada|malayalam|marathi|bengali|bangla|gujarati|punjabi|urdu|odia|oriya|sanskrit|nepali|arabic|persian|hebrew|japanese|chinese|mandarin|korean|russian|greek|thai|ukrainian)"
_INTO = re.compile(rf"\btranslat\w*\b.*\b{_LANGS}\b|\bhow\s+(?:do|to|would|can|will)\s+(?:(?:you|i|we|u)\s+)?(?:say|write)\b.*\bin\s+{_LANGS}\b|\bwhat(?:['’]?s|\s+is)\s+(?!.*\b(?:the|best|top|new|latest|famous|popular|a good|movies?|songs?|films?|news|poem|story)\b).{{1,40}}\bin\s+{_LANGS}\W*$|\b(?:say|write)\s+(?!(?:an?|me|my|the|some|down|about|to)\b).{{1,60}}\bin\s+{_LANGS}\b", re.I | re.S)


_SAME_IN = re.compile(rf"^\W*(?:(?:and|now|ok(?:ay)?|please|pls|same|then|can|could|you|u|also)\b\W*)*(?:(?:translate|write|give|say|put|make|change|convert|tell|show|send|want|need)\b\W*)?(?:(?:me|it|this|that|them|everything|the same|the (?:above|letter|text|message|mail|email|answer|whole thing))\b\W*)*"
                      rf"(?:in|into|to)?\s*({'|'.join(_INDIC)}|Marathi)(?:\s+(?:please|pls|script|language|letters|version|lo|mein|me|also|too|now))*\W*$", re.I)


def same_in(asked: str) -> str:
    """"Now in Telugu", after a letter: the language. Empty if anything else is wanted."""
    return m[1].title() if len(asked) < 80 and (m := _SAME_IN.match(asked)) else ""


def left_over(text: str) -> list[str]:
    """English words that a translation left standing. Names begin with a capital letter, and addresses stay as they are."""
    return list(dict.fromkeys(re.findall(r"(?<![\w./@-])[a-z]{4,}(?![\w/@-]|\.\w)", re.sub(r"https?://\S+|`[^`]*`", " ", text))))


def own_letters(asked: str) -> str:
    """The note for the model. A whole text from above needs no sounds after it."""
    whole = re.search(r"\b(?:it|this|that|above|them|everything)\b", asked, re.I) and ":" not in asked
    return "(Note from the app, not the user: write what you translate in the letters of its own language, never only in English letters" + (".)" if whole else ", and after each one, in brackets, how it sounds in English letters.)")


def translates(asked: str) -> bool:
    """A few words to put into a language with letters of its own: they are wanted in those letters."""
    return len(asked) <= 200 and bool(_INTO.search(asked)) and not re.search(rf"\b(?:english|roman|latin) (?:letters|script|alphabet|text)\b|\bto english\b|\bfrom {_LANGS}\b", asked, re.I)


_WRITE_IN = re.compile(r"\b(?:write|make|give|create|draft|prepare|compose|tell)\b.{3,220}?(?<!movies )(?<!films )(?<!songs )(?<!news )(?<!books )(?<!videos )(?<!channels )(?<!only )\bin\s+(\w+)(?:\s+(?:language|script|letters|please|pls|for me))*\W*$", re.I | re.S)


_CHANGES = re.compile(r"^\W*(?:(?:now|ok(?:ay)?|please|pls|and|also|but|can you|could you)\W+)*(?:make|write|rewrite|change|add|remove|shorten|give|try|keep|shorter|longer|funnier|again|another|more|less)\b", re.I)


def goes_on_in(asked: str, old: str) -> str:
    """"Now make it funny", after a script in Telugu: the language to go on in, or nothing."""
    if len(asked.split()) > 14 or not _CHANGES.match(asked) or re.search(rf"\benglish\b|\bin {_LANGS}\b", asked, re.I):
        return ""
    many = {k: sum(_script(c) == k for c in old) for k in _INDIC}
    best = max(many, key=many.get)
    return best if many[best] > 40 and many[best] > sum(c.isascii() and c.isalpha() for c in old) else ""


def writes_in(asked: str) -> bool:
    """"Write a reel script about filter coffee in telugu": it came in English letters, and half in English words."""
    return bool((m := _WRITE_IN.search(asked)) and m[1].lower() in map(str.lower, _INDIC)) and not re.search(r"\b(?:english|roman|latin)\b", asked, re.I)


def missing(text: str, asked: str) -> str:
    """The Indian language that was asked for and has not a single word in its own letters here, or nothing."""
    return next((k for k in _INDIC if re.search(rf"\b{k}\b", asked, re.I) and sum(_script(c) == k for c in text) < 2), "") if translates(asked) or writes_in(asked) else ""


# Telugu and Kannada are spoken as they are written, and their letters stand in the same order: the sounds are read off a table, because small models invent them
_VOWELS = {0x05: "a", 0x06: "aa", 0x07: "i", 0x08: "ee", 0x09: "u", 0x0A: "oo", 0x0B: "ru", 0x0E: "e", 0x0F: "e", 0x10: "ai", 0x12: "o", 0x13: "o", 0x14: "au"}
_SIGNS = {0x3E: "aa", 0x3F: "i", 0x40: "ee", 0x41: "u", 0x42: "oo", 0x43: "ru", 0x46: "e", 0x47: "e", 0x48: "ai", 0x4A: "o", 0x4B: "o", 0x4C: "au", 0x4D: ""}
_SOUNDS = dict(zip([*range(0x15, 0x29), *range(0x2A, 0x34), *range(0x35, 0x3A)], "k kh g gh ng ch chh j jh ny t th d dh n t th d dh n p ph b bh m y r r l l v sh sh s h".split()))


def sounds(text: str) -> str:
    """How Telugu or Kannada words sound, in English letters."""
    out, open_ = "", False  # open_: a consonant that still needs its vowel
    base = lambda c: next((a for a in (0xC00, 0xC80) if a <= ord(c) < a + 0x80), None)
    chars = [c for c in text if ord(c) not in (0x200C, 0x200D)]
    for i, c in enumerate(chars):
        at = ord(c) - b if (b := base(c)) is not None else None
        if open_ and at not in _SIGNS:
            out += "a"
        open_ = False
        if at is None:
            out += c
        elif at in _SOUNDS:
            out, open_ = out + _SOUNDS[at], True
        elif at == 0x02:
            after = _SOUNDS.get(ord(chars[i + 1]) - b, "") if i + 1 < len(chars) else ""
            out += "n" if after[:1] in tuple("kgcjtdn") and after else "m"
        else:
            out += _VOWELS.get(at) or _SIGNS.get(at) or {0x03: "h"}.get(at, "")
    return out + "a" * open_


_READ = re.compile(r"([\u0C00-\u0CFF][\u0C00-\u0CFF\u200c\u200d\s,.!?'’-]*?)(\s*[\"”*_]*\s*)\(([^()\u0C00-\u0CFF]{2,200})\)")


def heard(text: str) -> str:
    """The brackets after Telugu and Kannada words, with the sounds from the table. What stands there after a dash stays."""
    def put(m: re.Match) -> str:
        rest = re.search(r"\s*(?:[—–;:=]|\s-\s).*$", m[3], re.S)
        return f"{m[1]}{m[2]}({' '.join(sounds(m[1]).split()).strip(' .,!?')}{rest[0] if rest else ''})"
    return _READ.sub(put, text)


def strayed(text: str, asked: str) -> str:
    """The user wrote in Telugu letters, and most of the answer came in English letters. The language that was wanted, or nothing."""
    share = lambda t: {k: sum(_script(c) == k for c in t) for k in (*_INDIC, "Latin")}
    mine, its = share(asked), share(text)
    lang = max(_INDIC, key=mine.get)
    if mine[lang] < 10 or mine[lang] < mine["Latin"] * .8 or sum(its.values()) < 40 or re.search(r"english|roman|ఇంగ్లీ|ఆంగ్ల|अंग्रेज़|अंग्रेज|इंग्लिश|ஆங்கில|ಇಂಗ್ಲಿ|ಆಂಗ್ಲ|ইংরেজ|અંગ્રેજ", asked, re.I) or "```" in text:
        return ""
    return lang if its[lang] < sum(its.values()) * .5 else ""


def garbled(text: str) -> str:
    """The name of the language that this text gets wrong, or nothing. "WhatsAppలో" is fine: English words take Telugu endings."""
    count = {k: 0 for k in _INDIC}
    for c in text:
        if (s := _script(c)) in count:
            count[s] += 1
    lang = max(count, key=count.get)
    if count[lang] < 8:
        return ""
    for word in re.split(r"[\s.,;:!?()\[\]{}\"'“”‘’*_/|<>-]+", text):
        before = ""
        for c in word:
            s = _script(c)
            if not s or s == before:
                continue
            if before and (s in count and (before != "Latin" or unicodedata.category(c)[0] == "M") or before in count):
                return lang
            before = s
    return lang if any(re.search(r"[\u3040-\u30ff\u4e00-\u9fff\u0400-\u04ff]", line) and sum(_script(c) in count for c in line) > 8 for line in text.split("\n")) else ""

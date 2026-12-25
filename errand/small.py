"""Small sums and counts that have one right answer: roots, primes, factorials, Roman numerals, binary, words in a text."""
import math
import re

_L = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|so|what(?:['’]?s| is| are)?|whats|calculate|compute|find|tell me|give me|show me|the|write|convert|how (?:do you )?(?:much|many) is)\b[\s,]*)*"
_N = r"(\d{1,15}(?:\.\d{1,8})?)"
_I = r"(\d{1,15})"
_ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
_COUNT = re.compile(r"^\W*(?:(?:please|and|so|ok)\b[\s,]*)*(?:(?:count|how many)\s+(?:the\s+)?(?P<w>words|letters|characters|sentences|lines)(?:\s+(?:is|are|in|does|has|there|did you write|of))*\s*(?:it|this|that|these|the (?:text|answer|above|letter|essay|story|poem|post|email|message)|your answer|have)?|(?P<w2>word|letter|character|sentence|line) count(?:\s+(?:of|for|in))?\s*(?:it|this|that|the (?:text|answer|above|letter|essay|story|poem|post|email|message))?)\W*$", re.I)
_COUNT_THIS = re.compile(r"^\W*(?:(?:please|can you)\s+)*(?:(?:count|how many)\s+(?:the\s+)?(?P<w>words|letters|characters|sentences|lines)(?:\s+(?:are|in|there|this|here|of|the|following|text|sentence|paragraph))*|(?P<w2>word|letter|character|sentence|line) count(?:\s+(?:of|for|in|this|the|text))*)\s*[:\n]\s*(?P<x>.+)$", re.I | re.S)


def roman(n: int) -> str:
    out = ""
    for v, s in _ROMAN:
        out += s * (n // v)
        n %= v
    return out


def _from_roman(s: str) -> int:
    n = i = 0
    for v, r in _ROMAN:
        while s.startswith(r, i):
            n, i = n + v, i + len(r)
    return n if i == len(s) and roman(n) == s else 0


def _plain(v: float) -> str:
    return f"{v:,.6f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v):,}"


def _factors(n: int) -> dict[int, int]:
    out, d = {}, 2
    while d * d <= n:
        while n % d == 0:
            out[d], n = out.get(d, 0) + 1, n // d
        d += 1 if d == 2 else 2
    return {**out, **({n: out.get(n, 0) + 1} if n > 1 else {})}


def _written(f: dict[int, int]) -> str:
    up = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
    return " × ".join(f"{p}{str(k).translate(up) if k > 1 else ''}" for p, k in f.items())


_HOW = r"(?:(?:these|this|the|them|following|list|lists|words|names|numbers|items|cities|countries|fruits|animals|things|of|in|into|an?|alphabetically|alphabetical|alphabetic|numerically|numerical|ascending|descending|increasing|decreasing|reverse|reversed|order|from|to|a|z|a-z|z-a|smallest|largest|biggest|lowest|highest|low|high|small|large|big|first|last|by|name|me|for|please)\b[\s,.-]*)*"
_SORT = [re.compile(rf"^\W*(?:(?:please|can you|could you|pls)\s+)*(?P<w>sort|arrange|alphabeti[sz]e|order|put)\b\s*(?P<how>{_HOW})\s*[:\n]\s*(?P<x>.+?)\s*$", re.I | re.S), re.compile(rf"^\W*(?:(?:please|can you|could you|pls)\s+)*(?P<w>sort|arrange|alphabeti[sz]e)\s+(?:these\s+|this\s+|the following\s+)?(?:words\s+|names\s+|numbers\s+|list\s+)?(?P<x>[^:\n]*?,[^:\n]*?)(?P<how>(?:\s+(?:in|from|alphabetically|numerically|by name)\b[\s,.-]*{_HOW})?)\W*$", re.I)]


def sort(text: str) -> str:
    """"Sort these: mango, apple, cat": a model got even four words wrong."""
    m = next((m for rx in _SORT if (m := rx.match(text))), None)
    if not m or len(text) > 5000:
        return ""
    how, x = m["how"].lower(), m["x"]
    if m["w"].lower() in ("order", "put") and not re.search(r"alphabet|numeric|order|scending|creasing|a.z|to|first", how):
        return ""  # "order these: pizza, coke"
    if tail := re.search(rf"\s+(?P<how>(?:in|from|alphabetically)\b[\s,.-]*{_HOW})\W*$", x, re.I):
        how, x = f"{how} {tail['how'].lower()}", x[:tail.start()]
    rows = [re.sub(r"^\s*(?:[-*•]|\d{1,3}[.)])\s+", "", r).strip(" .;") for r in (x.splitlines() if "\n" in x.strip() else re.split(r"\s*[;,]\s*(?:and\s+)?(?!\d{3}\b(?<=\d,\d\d\d))|\s+and\s+", x) if re.search("[,;]", x) else x.split())]
    rows = [r for r in rows if r]
    if not re.search(r"[:\n]", text) and (len(rows) < 3 or not how.strip() and (m["w"].lower() == "arrange" or re.match(r"(?:out|of|by|my|me|a|an)\b", x, re.I))):
        return ""  # "arrange a trip, book a hotel"
    if len(rows) < 2 or any(len(r) > 120 for r in rows):
        return ""
    number = [float(r.replace(",", "")) if re.fullmatch(r"-?\d[\d,]*(?:\.\d+)?", r) else None for r in rows]
    down = bool(re.search(r"descending|decreasing|reverse|z.{0,4}a\b|(?:largest|biggest|highest|high|large|big)\s+(?:to|first)", how))
    done = [r for _, r in sorted(zip(number, rows), key=lambda p: p[0], reverse=down)] if None not in number else sorted(rows, key=lambda r: (r.casefold(), r), reverse=down)
    return "\n".join(f"{i}. {r}" for i, r in enumerate(done, 1)) if len(done) > 8 or "\n" in x.strip() else ", ".join(done)


def answer(text: str, above: str = "") -> str:
    """The answer, or nothing if this is about something else. above: the last answer, for "how many words is that"."""
    if done := sort(text):
        return done
    if m := _COUNT_THIS.match(text):
        return _counted(m["x"], (m["w"] or m["w2"]).lower())
    t = " ".join(text.split())
    if len(t) > 90:
        return ""
    if m := _COUNT.match(t):
        return _counted(above, (m["w"] or m["w2"]).lower()) if above else ""
    go = lambda rx: re.match(_L + rx + r"\W*$", t, re.I)
    if m := go(rf"(?:square ?root|sq\.? ?root|sqrt|root)\s*(?:of|\()?\s*{_N}\)?") or go(rf"√\s*{_N}"):
        v = math.sqrt(float(m[1]))
        return f"The square root of {_plain(float(m[1]))} is {'' if v == int(v) else 'about '}**{_plain(v)}**."
    if m := go(rf"cube ?root\s*(?:of)?\s*{_N}"):
        v = round(float(m[1]) ** (1 / 3), 9)
        return f"The cube root of {_plain(float(m[1]))} is {'' if v == int(v) else 'about '}**{_plain(v)}**."
    if m := go(rf"{_N}\s*(squared|cubed)") or go(rf"(square|cube) of {_N}"):
        a, b = m[1], m[2]
        n, k = (float(a), 2 if b.lower() == "squared" else 3) if b.lower() in ("squared", "cubed") else (float(b), 2 if a.lower() == "square" else 3)
        return f"{_plain(n)}{'²' if k == 2 else '³'} is **{_plain(n ** k)}**." if n < 1e5 else ""
    if m := go(rf"(?:factorial\s*(?:of)?\s*(\d{{1,3}})|(\d{{1,3}})\s*(?:!|factorial))"):
        n = int(m[1] or m[2])
        v = f"{math.factorial(n):,}"
        return f"{n}! is **{v}**." if n <= 25 else f"{n}! has {len(v.replace(',', ''))} digits. It is about **{math.exp(math.lgamma(n + 1) % math.log(10)):.3f} × 10^{int(math.lgamma(n + 1) / math.log(10))}**." if n <= 170 else ""
    if m := re.match(rf"^\W*(?:(?:tell me|so|and|if|check)\s+)*(?:(?:is|whether)\s+{_I}\s+(?:is\s+)?(?:a\s+)?prime(?: number)?|{_I}\s+is\s+(?:a\s+)?prime(?: number)?)\W*$", t, re.I):
        n = int(m[1] or m[2])
        f = _factors(n) if 1 < n < 10**12 else {}
        return "" if n >= 10**12 else f"No, {n} is not a prime number." if n < 2 else f"**Yes**, {n:,} is a prime number." if f == {n: 1} else f"**No**, {n:,} is not a prime number: {_written(f)}."
    if m := go(rf"(?:prime )?factors? (?:of )?{_I}") or go(rf"(?:prime )?factori[sz]ation (?:of )?{_I}") or go(rf"factori[sz]e {_I}"):
        n = int(m[1])
        if not 1 < n < 10**12:
            return ""
        f = _factors(n)
        all_ = sorted({a for a in range(1, int(n ** .5) + 1) if n % a == 0} | {n // a for a in range(1, int(n ** .5) + 1) if n % a == 0}) if n <= 10**8 else []
        return f"{n:,} = **{_written(f)}**." + (f" It can be divided by {', '.join(f'{a:,}' for a in all_)}." if 2 < len(all_) <= 40 else " It is a prime number." if len(all_) == 2 else "")
    if m := go(rf"(lcm|l\.c\.m\.?|least common multiple|lowest common multiple|hcf|gcd|h\.c\.f\.?|g\.c\.d\.?|highest common factor|greatest common divisor|greatest common factor)\s*(?:of|between|for)?\s*(\d{{1,9}}(?:\s*(?:,|and|&|\s)\s*\d{{1,9}}){{1,5}})"):
        ns = [int(x) for x in re.findall(r"\d+", m[2])]
        if 0 in ns:
            return ""
        least = m[1].lower()[0] == "l"
        return f"The {'lowest common multiple' if least else 'highest common factor'} of {', '.join(f'{n:,}' for n in ns[:-1])} and {ns[-1]:,} is **{(math.lcm if least else math.gcd)(*ns):,}**."
    if m := go(r"(?:roman numerals?\s*(?:for|of)?\s*(\d{1,4})|(\d{1,4})\s*(?:in|to|into|as)\s*(?:a\s+)?roman(?: numerals?| numbers?| letters?)?)"):
        n = int(m[1] or m[2])
        return f"{n} in Roman numerals is **{roman(n)}**." if 0 < n < 4000 else ""
    if m := go(r"(?-i:([MDCLXVI]{2,15}))\s*(?:in|to|as)\s*(?:normal |arabic |ordinary |a )?(?:numbers?|numerals?|digits|decimal)"):
        n = _from_roman(m[1])
        return f"{m[1]} is **{n:,}**." if n else ""
    if m := go(r"(?:(?:binary|bin)\s+)?([01]{2,40})\s*(?:from binary\s*)?(?:binary\s*)?(?:in|to|as|into)\s*(?:a\s+)?(?:decimal|normal number)"):
        return f"Binary {m[1]} is **{int(m[1], 2):,}**."
    if m := go(r"(\d{1,15})\s*(?:decimal\s*)?(?:in|to|as|into)\s*(binary|hex(?:adecimal)?|octal)"):
        n, k = int(m[1]), m[2].lower()[0]
        return f"{n:,} in {({'b': 'binary', 'h': 'hexadecimal', 'o': 'octal'})[k]} is **{format(n, {'b': 'b', 'h': 'X', 'o': 'o'}[k])}**."
    if m := go(r"(?:hex(?:adecimal)?\s+)?(?:0x)?([0-9a-f]{1,12})\s*(?:hex(?:adecimal)?\s*)?(?:in|to|as|into)\s*decimal"):
        return f"Hexadecimal {m[1].upper()} is **{int(m[1], 16):,}**." if re.search(r"hex|0x|[a-f]", t[:m.end(1) + 6], re.I) else ""
    return ""


def _counted(text: str, what: str) -> str:
    x = re.sub(r"[*_`#>|]+", " ", re.sub(r"\]\([^)]*\)", "] ", text)).strip()
    words, letters = len(re.findall(r"\S*\w\S*", x)), sum(c.isalpha() for c in x)
    sentences, lines = len([s for s in re.split(r"[.!?।]+(?:\s|$)|\n+", x) if re.search(r"\w", s)]), len([y for y in x.splitlines() if y.strip()])
    n = {"w": words, "s": sentences, "c": len(x)}.get(what[0], letters if what.startswith("le") else lines)
    name = what.rstrip("s")
    rest = [f"{v:,} {k}{'s' * (v != 1)}{more}" for k, v, more in (("word", words, ""), ("character", len(x), " with spaces"), ("sentence", sentences, "")) if k != name]
    return f"**{n:,} {name}{'s' * (n != 1)}** ({', '.join(rest)})."

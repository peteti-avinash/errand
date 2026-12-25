"""The "Total" under a table is added up here. A model that adds a row to a budget writes 20,500 where 19,900 is right."""
import re

from .files import number

_TOTAL = re.compile(r"^(?:grand |overall |final )?total(?:s| (?:amount|cost|costs|expenses?|price|budget|spent|spending|expenditure|bill))?:?$|^sum$|^(?:कुल|मोट)\S*(?: \S+)?$|^మొత్తం(?: \S+)?$", re.I)
_SIGNED = re.compile(r"\b(?:sub ?-?total|total|discount|less|paid|advance|refund|deduct\w*|minus|credit|income|salary|earn\w*|received|balance|left|remaining|others?|rest)\b", re.I)  # such a row may count the other way, or be a sum itself
_FIGURE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_bare = lambda c: re.sub(r"[*_`]+", "", c).strip()


def _written(v: float, like: list[str]) -> str:
    places = max((len(m[1]) for c in like if (m := re.search(r"\.(\d+)\s*\D*$", c))), default=0)
    s = f"{abs(v):.{places}f}"
    if not any("," in c for c in like):
        return s
    whole, _, rest = s.partition(".")
    if any(re.search(r"\d,\d\d,\d{3}|₹|\bRs\b|\bINR\b", c) for c in like) and not any(re.search(r"\d{3},\d{3},\d{3}|(?<!\d)\d{3},\d{3}(?!\d)", c) for c in like):
        head, tail = whole[:-3], whole[-3:]
        whole = (re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", head) + "," if head else "") + tail
    else:
        whole = f"{int(whole):,}"
    return whole + (f".{rest}" if rest else "")


_CUR = r"(?:₹|\$|€|£|Rs\.?|INR|USD)?\s*"
_AMOUNT = r"\d[\d,]*(?:\.\d+)?"
_SPAN = re.compile(rf"^{_CUR}({_AMOUNT})(?:\s*(?:–|—|-|to)\s*{_CUR}({_AMOUNT}))?(?:\s*(?:₹|€|INR|USD|EUR))?$", re.I)
_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.+?)\s*(?::|\s[–—-])\s*(.+)$")
_UNDER = re.compile(rf"^(\W*(?:[\w-]+\s+){{0,3}}total\b[^:\d₹$€£]{{0,40}}:?\W*?(?:(?:about|around|roughly|approx\w*\.?|~|≈)\s*)?)({_CUR}{_AMOUNT}(?:\s*(?:–|—|-|to)\s*{_CUR}{_AMOUNT})?)((?:\s*(?:per|a|/)\s*(?:month|year|week|day))?[\s*_.)]*)$", re.I)


def _span(cell: str) -> tuple[float, float] | None:
    """"₹3,000 – ₹10,000" is both, "₹500" twice the same. None for anything else, such as "₹10 per cup"."""
    m = _SPAN.match(re.sub(r"\s*\([^()\d]*\)\s*$", "", _bare(cell)).strip())
    a = [float(x.replace(",", "")) for x in m.groups() if x] if m else []
    return (a[0], a[-1]) if a and a[0] <= a[-1] else None


def _spanned(old: str, lo: float, hi: float, like: list[str]) -> str:
    """The same words with the right figures."""
    new = iter([_written(lo, like), _written(hi, like)])
    return re.sub(_AMOUNT, lambda m: next(new), old, count=2) if len(re.findall(_AMOUNT, old)) == 2 else old


def spans(text: str) -> str:
    """"Rent 3,000 to 10,000, gas 1,000 to 1,500 …, total about 15,000 to 35,000": from and to are added up, in a list and in a table. A little rounding is left alone."""
    lines, rows, table = text.split("\n"), [], []
    off = lambda said, sums: any(abs(a - b) > .1 * b for a, b in zip(said, sums)) and all(.4 * b < a < 2.5 * b for a, b in zip(said, sums) if b)
    for i, line in enumerate(lines):
        if re.match(r"\s*\|.*\|\s*$", line):
            rows, cells = [], line.strip()[1:-1].split("|")
            if all(re.fullmatch(r"\s*:?-+:?\s*", c) for c in cells):
                table = []
            elif not _TOTAL.match(_bare(cells[0])):
                table.append(cells)
            elif len(table) > 1 and all(len(r) == len(cells) for r in table) and not any(_SIGNED.search(_bare(r[0])) for r in table):
                for k in range(1, len(cells)):
                    above, said = [r[k] for r in table if _bare(r[k]) not in ("", "-", "–", "—")], _span(cells[k])
                    got = [_span(c) for c in above]
                    if said and said[0] < said[1] and len(got) > 1 and None not in got and off(said, s := (sum(a for a, _ in got), sum(b for _, b in got))):
                        cells[k] = _spanned(cells[k], *s, above)
                lines[i] = re.match(r"\s*", line)[0] + "|" + "|".join(cells) + "|"
            continue
        table = []
        if m := _UNDER.match(line):
            said, got = _span(m[2]), [v for _, v in rows]
            if said and said[0] < said[1] and len(got) > 2 and None not in got and not any(_SIGNED.search(n) for n, _ in rows) and off(said, s := (sum(a for a, _ in got), sum(b for _, b in got))):
                lines[i] = m[1] + _spanned(m[2], *s, [m[2]]) + m[3]
            rows = []
        elif m := _ITEM.match(line):
            rows.append((_bare(m[1]), _span(m[2])))
        elif line.strip():
            rows = []
    return "\n".join(lines)


_REST = re.compile(r"\b(?:left ?over|left|remaining|remainder|balance|buffer|spare|to spare|saved)\b[^\d\n|]{0,25}?(?P<n>\d[\d,]*(?:\.\d+)?)", re.I)


def right(text: str, known: str = "") -> str:
    """Corrects the total of a table whose rows can be added up. known: what the user said. If the rows are not theirs, only a small slip is corrected: a table may show just the largest parts of a whole."""
    if re.search(r"\btotal\b", text, re.I) and re.search(r"\d\s*(?:–|—|-|to)\s*(?:₹|\$|€|£|Rs\.?)?\s*\d", text):
        text = spans(text)
    if "|" not in text or not re.search(r"total|sum|कुल|मोट|మొత్తం", text, re.I):
        return text
    theirs = {float(x.replace(",", "")) for x in _FIGURE.findall(known)}
    lines, wrong, rows = text.split("\n"), {}, []
    for i, line in enumerate(lines):
        if not re.match(r"\s*\|.*\|\s*$", line):
            rows = []
            continue
        cells = line.strip()[1:-1].split("|")
        if all(re.fullmatch(r"\s*:?-+:?\s*", c) for c in cells):
            rows = []  # what stood above was the head
            continue
        if not _TOTAL.match(_bare(cells[0])):
            rows.append([_bare(c) for c in cells])
            continue
        if len(rows) < 2 or any(len(r) != len(cells) for r in rows) or any(_SIGNED.search(r[0]) for r in rows):
            continue
        for k in range(1, len(cells)):
            said, above = number(_bare(cells[k])), [r[k] for r in rows if r[k] not in ("", "-", "–", "—")]
            values = [number(c) for c in above]
            if said is None or len(values) < 2 or None in values:
                continue
            v = round(sum(values), 6)
            if abs(v - said) < .011 * max(1, len(values) * (said % 1 != 0)) or not (sum(x in theirs for x in values) * 2 >= len(values) or abs(v - said) <= .15 * abs(v)) or v < 0:
                continue
            new = _written(v, [*above, cells[k]])
            wrong[_FIGURE.search(cells[k])[0].rstrip(",")] = (v, [*above, cells[k]])
            cells[k] = _FIGURE.sub(new, cells[k], count=1)
            lines[i] = re.match(r"\s*", line)[0] + "|" + "|".join(cells) + "|"
    out = "\n".join(lines)
    for old, (v, like) in wrong.items():  # "Leftover: 3,050" of 10,000, when the total turned out to be 7,000 and not 6,950
        for m in reversed(list(_REST.finditer(out))):
            rest, was = float(m["n"].replace(",", "")), float(old.replace(",", ""))
            if any(abs(b - was - rest) < .5 for b in theirs | {float(x.replace(",", "")) for x in _FIGURE.findall(out)} if b > v):
                out = out[:m.start("n")] + _written(rest + was - v, [m["n"]]) + out[m.end("n"):]
    for old, (v, like) in wrong.items():  # "so you spend 20,500 a month"
        n = float(old.replace(",", ""))
        shown = {old, f"{n:,.0f}", f"{n:.0f}"} if n % 1 == 0 else {old}
        out = "\n".join(x if x.lstrip().startswith("|") else re.sub(rf"(?<![\d.,])(?:{'|'.join(re.escape(s) for s in sorted(shown, key=len, reverse=True))})(?![\d]|[.,]\d)", lambda m: _written(v, [c.replace(",", "") for c in like] if "," not in m[0] else [m[0], *like]), x) for x in out.split("\n"))
    return out


_TIME = r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|min)\b"
_DAY_HEAD = re.compile(r"^(\W*(?:day|week|session|part|morning|afternoon|evening)\b[^\n]*?)((?:\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h|minutes?|mins?)(?:\s*(?:and\s*)?\d+\s*(?:minutes?|mins?|min))?)(\s*(?:in )?(?:total)?[\s):*_]*)$", re.I)


def _minutes(text: str) -> float:
    return sum(float(n) * (60 if u[0].lower() == "h" else 1) for n, u in re.findall(_TIME, text, re.I))


def hours(text: str) -> str:
    """"Day 1 (3 hours)" over parts of 10, 15 and 15 minutes. Added up only if every part has its time, and nothing is done several times."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if not (m := _DAY_HEAD.match(line)) or re.match(r"\s*(?:[-*•]\s|\d+[.)]\s)", line):
            continue
        rows = []
        for x in lines[i + 1:]:
            if not re.match(r"\s*(?:[-*•]|\d+[.)])\s", x):
                if x.strip() or rows:
                    break
                continue
            rows.append(x)
        if len(rows) < 2 or any(not re.search(_TIME, x, re.I) or re.search(r"\d\s*(?:x|×|–|-|to)\s*\d|[x×]\s*\d|\b(?:each|every|per|times|twice|daily|repeat|optional|a day|or)\b|\d[:.]\d\d\s*(?:am|pm|–|-)", x, re.I) for x in rows):
            continue
        real, said = round(sum(map(_minutes, rows))), _minutes(m[2])
        if abs(real - said) > .25 * real:
            h, rest = divmod(real, 60)
            lines[i] = m[1] + " ".join(x for x in (f"{h} hour{'s' * (h != 1)}" if h else "", f"{rest} minutes" if rest else "") if x) + m[3]
    return "\n".join(lines)

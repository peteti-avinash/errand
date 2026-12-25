"""Small work on the table above: a total, an average, ranks, and who is highest. Done here, because a model adds a second, wrong average under the right one, or looks for the topper on the web."""
import re

from .files import number

_L = r"^\W*(?:(?:please|pls|can you|could you|and|also|now|ok|so|then|hey|tell me|show me|give me)\b[\s,]*)*"
_SUM = re.compile(rf"{_L}(?:add|put|include|insert|calculate|give|show|find|what is|what['’]?s)\s+(?:me\s+)?(?:(?:a|an|the|its|their)\s+)?(?:row\s+(?:for|with)\s+(?:the\s+)?)?(?P<w>total|sum|average|avg|mean)(?P<w2>\s+and\s+(?:the\s+)?(?:total|sum|average|avg|mean))?(?:\s+(?:row|line|marks|too|also|as well|below|at the (?:end|bottom)|(?:to|in|of) (?:it|this|that|the table)))*\W*$", re.I)
_RANK = re.compile(rf"{_L}(?:add|put|include|insert|give|show)\s+(?:me\s+)?(?:(?:a|the|their)\s+)?(?:ranks?|rankings?|positions?)(?:\s+(?:column|too|also|as well|(?:to|in) (?:it|this|that|the table)))*\W*$", re.I)
_TOP = re.compile(rf"{_L}(?:who|which(?:\s+(?:one|item|person|student|\w+))?|what)(?:\s+all)?(?:['’]?s|\s+(?:is|are|was|has|have|had|got|gets|scored|costs?|comes?|came))\s+(?:the\s+)?(?P<w>topper|top(?: scorer)?|first|winner|highest|most|maximum|max|best|biggest|largest|lowest|least|minimum|min|smallest|last|cheapest|costliest|most expensive|priciest|cheaper|costlier|more expensive|less expensive|lighter|lightest|heavier|heaviest|bigger|larger|smaller|higher|lower|longer|longest|shorter|shortest)(?:\s+(?P<c>[a-z][\w ()/%-]{{1,30}}?))?(?:\s+(?:here|in (?:it|this|that|the (?:table|list|class))|of (?:them|these|all)))?\W*$", re.I)
_ASKS = re.compile(rf"{_L}(?:what|find|calculate)", re.I)
_SORT = re.compile(rf"{_L}(?:sort|order|arrange|rank)\s+(?:(?:it|this|that|them|these|the (?:table|list|rows))\s+)?(?:by|on|according to|based on)\s+(?:the\s+)?(?P<c>[a-z][\w ()/%-]{{0,30}}?)(?:\s*,?\s+(?P<how>(?:in\s+)?(?:descending|ascending|increasing|decreasing)(?: order)?|(?:from\s+)?(?:high(?:est)?|low(?:est)?|large(?:st)?|small(?:est)?|a)\s+to\s+(?:high(?:est)?|low(?:est)?|large(?:st)?|small(?:est)?|z)|(?:highest|lowest|largest|smallest|cheapest) first))?\W*$", re.I)
_LOW = {"lowest", "least", "minimum", "min", "smallest", "last", "cheapest", "cheaper", "less expensive", "lighter", "lightest", "smaller", "lower", "shorter", "shortest"}
_OF = [(re.compile(r"cheap|expensive|cost|pric", re.I), re.compile(r"\b(?:price|cost|fee|fare|rent)\b", re.I)), (re.compile(r"light|heav", re.I), re.compile(r"\bweight\b", re.I))]  # what "cheaper" and "lighter" are about
_OWN = re.compile(r"^(?:grand |overall |class )?(?:total|sum|average|avg|mean|median)\b", re.I)
_bare = lambda c: re.sub(r"[*_`]+", "", c).strip()


def last_table(text: str) -> list[list[str]]:
    """The cells of the last table, the head first. Empty if there is none, or if its rows are not alike."""
    got: list[list[list[str]]] = [[]]
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|") and len(s) > 2:
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", s[1:-1])]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                got[-1].append(cells)
        elif got[-1]:
            got.append([])
    t = next((t for t in reversed(got) if len(t) > 2), [])
    return t if t and len({len(r) for r in t}) == 1 and len(t[0]) > 1 else []


def _figures(rows: list[list[str]]) -> dict[int, list[float]]:
    """The columns that hold nothing but amounts. A column that only counts the rows, or holds years, is none of them."""
    out = {}
    for k in range(1, len(rows[0])):
        v = [number(_bare(r[k])) for r in rows]
        if None not in v and not all(x % 1 == 0 and 1900 <= x <= 2100 for x in v):
            out[k] = v
    return out


def _shown(v: float, like: list[str]) -> str:
    s = f"{v:,.2f}".rstrip("0").rstrip(".") if any("," in c for c in like) else f"{v:.2f}".rstrip("0").rstrip(".")
    sign = re.match(r"\s*(₹|\$|€|£|Rs\.?\s?)", like[0])
    return (sign[1] if sign else "") + s


def _side_by_side(m: re.Match, t: list[list[str]]) -> str:
    """"Which is the cheapest" for a comparison: every column is a thing, and one row holds the prices."""
    w, c = m["w"].lower(), (m["c"] or "").lower().strip()
    about = next((row for said, row in _OF if said.search(w)), None) or (re.compile(rf"\b{re.escape(c.rstrip('s'))}s?\b", re.I) if c else None)
    rows = [r for r in t[1:] if about and about.search(_bare(r[0]))]
    if len(rows) != 1 or c and not about.search(c) and any(said.search(w) for said, _ in _OF):
        return ""
    cells, names = [_bare(x) for x in rows[0][1:]], [_bare(h) for h in t[0][1:]]
    got = [re.search(r"(₹|\$|€|£|\bRs\.?|\bINR|\bUSD)?\s*(\d[\d,]*(?:\.\d+)?)\s*-?\s*([a-z\"”″%]*)", x, re.I) for x in cells]
    if len(cells) < 2 or None in got or len({((g[1] or "").lower().rstrip("."), "" if g[1] else g[3].lower()) for g in got}) != 1 or not (got[0][1] or got[0][3]):
        return ""  # "$799" and "₹82,900" cannot be compared here
    v = [float(g[2].replace(",", "")) for g in got]
    ends = [float(e[1].replace(",", "")) if (e := re.search(r"\d\s*(?:–|—|-|to)\s*(?:₹|\$|€|£|Rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)", x)) else n for x, n in zip(cells, v)]
    top = min(v) if w in _LOW else max(v)
    if ends != v:  # "₹250 – ₹800": the one that wins has to win at both ends
        best = [i for i in range(len(v)) if all((v[i] <= v[k] and ends[i] <= ends[k]) if w in _LOW else (v[i] >= v[k] and ends[i] >= ends[k]) for k in range(len(v)))]
        if len(best) != 1:
            return ""
    if v.count(top) == len(v) and ends == v:
        return f"No difference there: {_bare(rows[0][0])} is {cells[0]} for {'both' if len(v) == 2 else 'all of them'}."
    first = [n for n, x in zip(names, v) if x == top] if ends == v else [names[best[0]]]
    rest = "; ".join(f"{n}: {x}" for n, x in zip(names, cells) if n not in first)
    return f"**{' and '.join(first)}**. {_bare(rows[0][0])}: {cells[names.index(first[0])]}. {rest}."


def _drawn(t: list[list[str]]) -> str:
    return "\n".join(f"| {' | '.join(r)} |" for r in (t[0], ["---"] * len(t[0]), *t[1:]))


def answer(text: str, said: str) -> str:
    """The answer or the new table, or "" if this is about something else. said: the answer above."""
    text = " ".join(text.split())
    if len(text) > 100 or "|" not in said or not (_SUM.match(text) or _RANK.match(text) or _TOP.match(text) or _SORT.match(text)) or not (t := last_table(said)):
        return ""
    if (m := _TOP.match(text)) and (side := _side_by_side(m, t)):
        return side
    head, rows = t[0], [r for r in t[1:] if not _OWN.match(_bare(r[0]))]
    own = t[1 + len(rows):]
    if m := _SORT.match(text):
        c = m["c"].lower().strip()
        k = next((k for k, x in enumerate(head) if (h := re.sub(r"\s*\(.*\)", "", _bare(x)).lower()) == c or h.rstrip("s") == c.rstrip("s")), None)
        if k is None or t[1:1 + len(rows)] != rows:
            return ""
        v, how = [number(_bare(r[k])) for r in rows], (m["how"] or "").lower()
        up = bool(re.search(r"^(?:in )?(?:asc|incr)|^(?:from )?(?:low|small|a)|^cheapest", how)) if how else None in v or bool(re.search(r"price|cost|fee|rate|date|age|rank|no\b", head[k], re.I))
        keys = v if None not in v else [_bare(r[k]).casefold() for r in rows]
        return _drawn([head, *(r for _, r in sorted(zip(keys, rows), key=lambda p: p[0], reverse=not up)), *own])
    if len(rows) < 2 or t[1:1 + len(rows)] != rows or not (figures := _figures(rows)) or re.fullmatch(r"#|no\.?|s\.? ?no\.?|sl\.? ?no\.?|rank", _bare(head[0]), re.I):
        return ""
    if m := _SUM.match(text):
        if _ASKS.match(text) and len(figures) == 1 and not m["w2"]:
            k, v = next(iter(figures.items()))
            word = "total" if m["w"].lower() in ("total", "sum") else "average"
            return f"The {word} of {_bare(head[k]) if re.search(r'[A-Z].*[A-Z]|[(₹$]', head[k]) else _bare(head[k]).lower()} is **{_shown(sum(v) / (1 if word == 'total' else len(v)), [r[k] for r in rows])}**."
        out = [*t]
        for w in re.findall(r"total|sum|average|avg|mean", f"{m['w']} {m['w2'] or ''}", re.I):
            word = "Total" if w.lower() in ("total", "sum") else "Average"
            line = [f"**{word}**"] + [f"**{_shown(sum(v) / (1 if word == 'Total' else len(v)), [r[k] for r in rows])}**" if (v := figures.get(k)) else "" for k in range(1, len(head))]
            out = [r for r in out if _bare(r[0]).lower() != word.lower()] + [line]
        return _drawn(out)
    one = list(figures) if len(figures) == 1 else []
    if m := _TOP.match(text):
        w, c = m["w"].lower(), (m["c"] or "").lower().strip()
        if c:
            one = [k for k in figures if (h := _bare(head[k]).lower()) == c or h.rstrip("s") == c.rstrip("s") or re.sub(r"\s*\(.*\)", "", h) == c]
        elif re.search(r"cheap|expensive|cost|pric", w):
            one = [k for k in figures if re.search(r"price|cost|amount|rate|fee|₹|rs\b", head[k], re.I)]
        elif re.search(r"light|heav", w):
            one = [k for k in figures if re.search(r"weight", head[k], re.I)]
        elif w in ("best", "first", "last", "winner"):
            one = [k for k in one if re.search(r"marks?|scores?|points?|runs|wins|grade", head[k], re.I)]  # the best phone is not the one with the highest price
        if len(one) != 1:
            return ""
        v, k = figures[one[0]], one[0]
        top = min(v) if w in _LOW else max(v)
        who = [_bare(r[0]) for r, x in zip(rows, v) if x == top]
        h = _bare(head[k])
        if len(who) == len(rows):
            return f"They are all the same: {h} {_bare(rows[0][k])}."
        return f"**{' and '.join(', '.join(who).rsplit(', ', 1))}** {'has' if len(who) == 1 else 'have'} the {'lowest' if w in _LOW else 'highest'} {h if re.search(r'[A-Z].*[A-Z]|[(₹$]', h) else h.lower()}: **{_bare(rows[v.index(top)][k])}**."
    if len(one) != 1 or any(re.fullmatch(r"ranks?|positions?", _bare(h), re.I) for h in head):
        return ""
    v = figures[one[0]]
    return _drawn([[*head, "Rank"], *([*r, str(1 + sum(y > x for y in v))] for r, x in zip(rows, v)), *([*r, ""] for r in own)])

"""Unequal shares and settling up: "split 2400 between 5 people, ravi pays double", "divide 1000 between ravi and sita in the ratio 2:3", "ravi paid 1200, sita paid 600 and i paid 300, split equally".
A model gave shares that added up to 1600 for a bill of 2400."""
import re

from . import money, spent

_A = spent._AMT
_COUNT = {"one": 1, "a": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_SOME = r"(?:people|persons?|friends|of us|members|guys|ways|roommates|kids|children|adults|colleagues|students)"
_WHO = r"(?P<w>(?:(?:\d{1,2}|" + "|".join(_COUNT) + rf")\s+(?:of\s+them|kids|children|{_SOME})|(?!(?:the|rest|others?|each|everyone|all|who|how|and|then|bill|total|we|they)\b)[a-z][a-z'.]{{0,20}}))"
_MUCH = r"(?P<x>double|twice|triple|thrice|half|nothing|zero|\d(?:\.\d+)?\s*(?:x|times)|\d{1,3}(?:\.\d+)?\s*(?:%|percent|per cent))"
_FIRST = re.compile(rf"^\W*(?:(?:please|can you|ok|so|now|hey)\b[\s,]*)*(?:split|divide|share|distribute)\s+(?:(?:the|a)\s+)?(?:(?:bill|dinner|lunch|rent|cost|amount|total|expense)\s+(?:of\s+)?)?{_A}\s+(?:unequally\s+)?(?:(?:between|among(?:st)?|for|with|by|into)\s+)?(?P<rest>.+?)[\s.?!]*$", re.I)
_PAYS = re.compile(rf"\b{_WHO}\s+(?:will\s+|should\s+|has\s+to\s+|must\s+)?(?:pays?|gets?|takes?|owes?|gives?|contributes?)\s+(?:only\s+|just\s+)?(?:for\s+)?(?:{_MUCH}(?:\s+(?:of\s+it|the\s+(?:share|amount|others|rest)|as\s+much|share|what\s+the\s+others\s+(?:do|pay)))?|(?:exactly\s+)?{_A})", re.I)
_RATIO = re.compile(r"[\s,]*(?:in|with|by|at)\s+(?:the\s+|a\s+)?ratio\s*(?:of\s+)?(\d+(?:\.\d+)?(?:\s*(?::|to|is to)\s*\d+(?:\.\d+)?)+)", re.I)
_PAID = re.compile(rf"\b(?P<w>(?!(?:who|have|has|had|and|then|we|they|he|she|the|already)\b)[a-z][a-z'.]{{0,20}})\s+(?:have\s+|has\s+|had\s+)?(?:paid|spent|gave|put in)\s+(?:(?P<none>nothing|zero|0)\b|{_A})(?:\s*\b(?:for|on)\s+(?:the\s+)?(?!(?:and|then|split)\b)[a-z]+(?:\s+(?!and\b|then\b|split\b)[a-z]+)?)?", re.I)
_SETTLE = re.compile(r"\b(?:split\s+(?:it\s+|this\s+|everything\s+|all\s+)?(?:equally|evenly)|equal(?:ly)?|evenly|settle(?:\s+up)?|who\s+(?:owes|pays|gives|has\s+to\s+pay)|how\s+(?:do|should|can)\s+we\s+(?:split|settle)|split\s+(?:it|this))\b", re.I)
_LEFT = re.compile(r"\b(?:and|then|the|rest|others?|equally|evenly|equal|share[sd]?|split|between|among|of|us|them|it|this|each|remaining|normal|same|amount|pays?|how|much|does|do|should|we|everyone|person|people|what|is|will|have|to|one|for|from|in|settle|up|who|owes?|whom|gives?|everything|all|our|trip|please|money|bill|so|can|you|now)\b|[^\w]+", re.I)


def _name(s: str) -> str:
    return "You" if s.lower() in ("i", "me", "myself") else s if re.match(r"\d|(?:" + "|".join(_COUNT) + r")\s", s, re.I) else s[:1].upper() + s[1:]


def _amount(m: re.Match) -> tuple[float, str]:
    return spent._amount(m)


def _parts(x: str) -> float:
    x = x.lower()
    return {"double": 2, "twice": 2, "triple": 3, "thrice": 3, "half": .5, "nothing": 0, "zero": 0}.get(x) if not x[0].isdigit() else float(re.match(r"[\d.]+", x)[0])


def _people(x: str) -> tuple[int, list[str]] | None:
    """"5 people": how many. "me, ravi and sita": their names."""
    x = re.sub(r"\b(?:equally|evenly|unequally)\b", "", x, flags=re.I).strip(" ,.")
    if m := re.fullmatch(rf"(?:the\s+)?(\d{{1,2}}|{'|'.join(_COUNT)})(?:\s+{_SOME})?", x, re.I):
        n = _COUNT.get(m[1].lower()) or int(m[1])
        return (n, []) if n > 1 else None
    names = [w for w in re.split(r"\s*(?:,|&|\band\b)\s*", x) if w]
    return (len(names), [_name(w) for w in names]) if len(names) > 1 and all(re.fullmatch(r"[A-Za-z][A-Za-z'.]{0,20}", w) for w in names) else None


_IF = re.compile(r"^\W*(?:(?:and|but|ok(?:ay)?|now|then|also|no|actually|what\s+(?:if|about|when)|how\s+about|if|suppose|say)\b[\s,]*)*", re.I)


def _again(t: str, last: dict) -> dict | None:
    """"What if ravi pays triple", "and sita pays nothing", "what if we are 6": the same bill with other shares."""
    t, n = t[_IF.match(t).end():].strip(" .?!"), last["n"]
    rows = [list(r) for r in last["rows"]]
    rest = next((r for r in rows if r[0].endswith(" others") or r[0] == "The other one"), None)
    if m := re.fullmatch(rf"(?:we\s+are|there\s+are|it\s+is|for|between|with|among)?\s*(\d{{1,2}})\s*{_SOME}?", t, re.I):
        k = int(m[1]) - sum(r[1] for r in rows if r is not rest)
        if not rest or k < 1 or len(rows) == 1:  # one row: an equal split, which is written elsewhere
            return None
        rest[:2] = [f"{k} others" if k > 1 else "The other one", k]
        return {**last, "rows": rows}
    m = _PAYS.fullmatch(t)
    if not m:
        return None
    x, w = m["x"], _name(m["w"])
    new = [None, round(n * _parts(x) / 100, 2)] if x and re.search(r"%|per", x) else [_parts(x), None] if x else [None, _amount(m)[0]]
    if row := next((r for r in rows if r[0] == w), None):
        row[2:] = new
    elif rest and rest[1] > 0 and not re.match(rf"(?:\d|{'|'.join(_COUNT)}\s)", w, re.I):
        rest[1] -= 1
        rest[0] = f"{rest[1]} others" if rest[1] > 1 else "The other one"
        rows = [r for r in rows if r is not rest] + [[w, 1, *new]] + ([rest] if rest[1] else [])
    else:
        return None
    return {**last, "rows": rows} if _fits(n, rows) else None


def equal(q) -> dict | None:
    """An equal split from before, so that "what if ravi pays double" can go on from there."""
    if not isinstance(q, dict) or q.get("do") != "split":
        return None
    names = [*q["who"], *(["You"] if q.get("me") else [])]
    return {"n": q["n"], "cur": q["cur"], "rows": [[w, 1, 1.0, None] for w in names] if names else [[f"{q['k']} others", q["k"], 1.0, None]]}


def _ahead(t: str, last: dict) -> dict | None:
    """"Ravi paid 1000 already", after "split 2450 between 3": the same bill. A model answered in Hindi and asked what for."""
    ahead = [p for p in _PAID.finditer(t) if not p["none"]]
    if not ahead or not last.get("n") or _LEFT.sub("", re.sub(r"\b(?:but|and|also|ok|so|already|in advance|advance|before|so far|earlier|though)\b", " ", _PAID.sub(" ", t), flags=re.I)):
        return None
    if "k" in last:
        k, who, had = last["k"], list(last["who"]), dict(last["had"])
    elif rows := last.get("rows"):
        if len({(r[2] or 0) / 1 for r in rows}) > 1 or any(r[3] is not None for r in rows):
            return None  # the shares are not equal: that needs the whole sentence
        k = sum(r[1] for r in rows)
        who, had = [r[0] for r in rows] if len(rows) == k > 1 else [], {}
    else:
        return None
    for p in ahead:
        had[_name(p["w"])] = _amount(p)[0]
    if len(had) > k or who and not set(had) <= set(who) or sum(had.values()) > last["n"]:
        return None
    return {"n": last["n"], "cur": last["cur"], "k": k, "who": who, "had": [list(x) for x in had.items()]}


def _fits(n: float, rows: list) -> bool:
    left = n - sum(r[1] * r[3] for r in rows if r[3] is not None)
    return left >= 0 and (sum(r[1] * r[2] for r in rows if r[2] is not None) > 0 or not left)


def read(text: str, last: dict | None = None) -> dict | None:
    """{n, cur, rows: [[name, how many people, weight or None, fixed amount or None]]} or {cur, paid: [[name, amount]]}."""
    t = " ".join(text.split())
    if last and last.get("rows") and len(t) <= 80 and (q := _again(t, last)):
        return q
    if last and len(t) <= 80 and (q := _ahead(t, last)):
        return q
    if len(t) > 220 or not re.search(r"\d", t):
        return None
    paid = [(_name(m["w"]), 0.0, "") if m["none"] else (_name(m["w"]), *_amount(m)) for m in _PAID.finditer(t)]
    if len(paid) > 1 and _SETTLE.search(t) and len({w for w, *_ in paid}) == len(paid) and not _LEFT.sub("", _SETTLE.sub(" ", _PAID.sub(" ", t))):
        return {"cur": next((c for *_, c in paid if c), ""), "paid": [[w, a] for w, a, _ in paid]}
    if not (m := _FIRST.match(t)):
        return None
    n, cur = _amount(m)
    rest, ratio = m["rest"], _RATIO.search(m["rest"])
    if ratio:
        got, w = _people((rest[:ratio.start()] + rest[ratio.end():]).strip(" ,")), [float(x) for x in re.split(r"\s*(?::|is to|to)\s*", ratio[1])]
        names = got[1] if got and got[1] else [f"Part {i}" for i in range(1, len(w) + 1)] if not (rest[:ratio.start()] + rest[ratio.end():]).strip(" ,") or got and got[0] == len(w) else []
        return {"n": n, "cur": cur, "rows": [[a, 1, b, None] for a, b in zip(names, w)]} if names and len(names) == len(w) and sum(w) > 0 else None
    pays = list(_PAYS.finditer(rest))
    if not pays and (ahead := [p for p in _PAID.finditer(rest) if not p["none"]]):
        got = _people(re.sub(r"\s*(?:,|\b(?:and|but|where|if|with|though|since|because)\b)\s*$", "", rest[:ahead[0].start()].strip(" ,"), flags=re.I))
        had = [[_name(p["w"]), _amount(p)[0]] for p in ahead]
        if not got or _LEFT.sub("", re.sub(r"\b(?:but|already|in advance|advance|before|so far|earlier|though)\b", " ", _PAID.sub(" ", rest[ahead[0].start():]), flags=re.I)):
            return None
        return {"n": n, "cur": cur, "k": got[0], "who": got[1], "had": had} if len({w for w, _ in had}) == len(had) <= got[0] and (not got[1] or {w for w, _ in had} <= set(got[1])) and sum(a for _, a in had) <= n else None
    if not pays or not (got := _people(re.sub(r"\s*(?:,|\b(?:and|but|where|if|with)\b)\s*$", "", rest[:pays[0].start()].strip(" ,"), flags=re.I))):
        return None
    if _LEFT.sub("", re.sub(r"\bbut\b|\bwhere\b|\bif\b", " ", _PAYS.sub(" ", rest[pays[0].start():]), flags=re.I)):
        return None  # something else is said there
    k, names = got
    rows, used = [], 0
    for p in pays:
        w = p["w"]
        c = re.match(rf"(\d{{1,2}}|{'|'.join(_COUNT)})\s", w, re.I)
        many = (_COUNT.get(c[1].lower()) or int(c[1])) if c else 1
        if names and _name(w) not in names:
            return None
        x = p["x"]
        if x and re.search(r"%|per", x):
            rows.append([_name(w), many, None, round(n * _parts(x) / 100, 2)])
        else:
            rows.append([_name(w), many, _parts(x), None] if x else [_name(w), many, None, _amount(p)[0]])
        used += many
    others = [x for x in names if x not in {r[0] for r in rows}]
    if used > k or len({r[0] for r in rows}) < len(rows):
        return None
    rows += [[x, 1, 1.0, None] for x in others] if names else [[f"{k - used} others" if k - used > 1 else "The other one", k - used, 1.0, None]] if k > used else []
    return {"n": n, "cur": cur, "rows": rows} if _fits(n, rows) else None


def answer(q: dict, home: str) -> str:
    cur = q["cur"] or home
    show = lambda x: money.written(round(x, 2), cur)
    if "had" in q:  # "split 2350 between 4 people but ravi paid 500 already": a model let everyone pay Ravi
        each, had = q["n"] / q["k"], dict(q["had"])
        out, rest = [], [w for w in q["who"] if w not in had]
        for w, a in had.items():
            you, d = w == "You", round(each - a, 2)
            out.append(f"- {w}: {show(a)} is paid, so " + (f"**{show(d)}** more" if d > .005 else f"{'you get' if you else 'gets'} **{show(-d)}** back from the others" if d < -.005 else "nothing more"))
        out += [f"- {w}: **{show(each)}**" for w in rest] or ([f"- The other {q['k'] - len(had)}: **{show(each)}** each"] if q["k"] - len(had) > 1 else [f"- The other one: **{show(each)}**"] if q["k"] > len(had) else [])
        left = round(q["n"] - sum(had.values()), 2)
        return f"The share is **{show(each)}** each.\n\n" + "\n".join(out) + (f"\n\nI count what was paid already towards the bill of {show(q['n'])}, so {show(left)} is still open." if left > .005 else "\n\nThe bill itself is paid in full.")
    if "paid" in q:
        total, k = sum(a for _, a in q["paid"]), len(q["paid"])
        each = total / k
        owes, gets = [[w, round(each - a, 2)] for w, a in q["paid"] if each - a > .005], [[w, round(a - each, 2)] for w, a in q["paid"] if a - each > .005]
        out = []
        owes.sort(key=lambda x: -x[1])
        gets.sort(key=lambda x: -x[1])
        while owes and gets:
            x = round(min(owes[0][1], gets[0][1]), 2)
            out.append(f"- {owes[0][0]} {'pay' if owes[0][0] == 'You' else 'pays'} {'you' if gets[0][0] == 'You' else gets[0][0]} **{show(x)}**")
            owes[0][1], gets[0][1] = round(owes[0][1] - x, 2), round(gets[0][1] - x, 2)
            owes, gets = [r for r in owes if r[1] > .02], [r for r in gets if r[1] > .02]
        return f"Together that is {show(total)}, so **{show(each)}** each for {k}." + ("\n\nTo be even:\n\n" + "\n".join(out) if out else " Everyone has paid the same, so nobody owes anything.")
    left = q["n"] - sum(r[1] * r[3] for r in q["rows"] if r[3] is not None)
    unit = left / (sum(r[1] * r[2] for r in q["rows"] if r[2] is not None) or 1)
    rows = [(w, k, f if f is not None else unit * p) for w, k, p, f in q["rows"]]
    return "\n".join(f"- {w}: **{show(x)}**{' each' if k > 1 else ''}" for w, k, x in rows) + f"\n\nTogether {show(q['n'])}."

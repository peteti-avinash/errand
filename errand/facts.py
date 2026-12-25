"""Facts with a date from Wikidata, the free database of Wikipedia: population, area, height, age, who governs. No key and no search engine is needed. It receives the name that is asked about, nothing else.

Whatever is not clear (two people of that name, two in office) is left to the browser."""
import datetime as dt
import re
import time

import httpx

URL = "https://www.wikidata.org/w/api.php"
WHO = {"User-Agent": "Errand/0.1 (personal assistant on the user's own computer)"}
_X = r"(?P<x>[^\W\d_][\w .,'’&()-]{1,60}?)"
_L = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|so|and|also|tell me|do you know|can you tell me|i want to know)\b[\s,]*)*"
_E = r"(?:\s+(?:now|today|currently|right now|at present|at the moment|please|in 20\d\d|exactly|roughly|approximately))*\W*$"
_WHAT = r"(?:what(?:['’]?s| is| was)\s+|whats\s+)?(?:the\s+)?(?:(?:current|total|latest|exact|present)\s+)*"
_ASKS = [("population", rf"{_L}{_WHAT}population\s+(?:of|in)\s+(?:the\s+)?{_X}{_E}"), ("population", rf"{_L}how many people\s+(?:live|are|are there|stay)\s+in\s+(?:the\s+)?{_X}{_E}"), ("population", rf"{_L}(?:what(?:['’]?s| is)\s+)?{_X}(?:['’]s)?\s+population{_E}"),
         ("area", rf"{_L}{_WHAT}(?:land\s+)?(?:area|size)\s+of\s+(?:the\s+)?{_X}{_E}"), ("area", rf"{_L}how (?:big|large) is\s+(?:the\s+)?{_X}{_E}"),
         ("height", rf"{_L}{_WHAT}(?:height|elevation)\s+of\s+(?:the\s+)?{_X}{_E}"), ("height", rf"{_L}how (?:tall|high) is\s+(?:the\s+)?{_X}{_E}"),
         ("length", rf"{_L}{_WHAT}length\s+of\s+(?:the\s+)?{_X}{_E}"), ("length", rf"{_L}how long is\s+(?:the\s+)?(?P<x>(?:river\s+[\w .-]{{2,30}}?|[\w .-]{{2,30}}?\s+(?:river|bridge|canal|tunnel))){_E}"),
         ("age", rf"{_L}how old (?:is|was)\s+{_X}{_E}"), ("age", rf"{_L}{_WHAT}age of\s+{_X}{_E}"), ("born", rf"{_L}when (?:was|is)\s+{_X}\s+born{_E}"), ("born", rf"{_L}{_WHAT}(?:date of birth|birth ?day|birth ?date|dob)\s+of\s+{_X}{_E}"), ("born", rf"{_L}{_X}(?:['’]s)?\s+(?:date of birth|birth ?date|dob){_E}"), ("died", rf"{_L}when did\s+{_X}\s+die{_E}"),
         ("state", rf"{_L}(?:who(?:['’]?s| is)\s+|name\s+)?(?:the\s+)?(?:current\s+|present\s+)?(?P<job>president|king|queen|emperor)\s+of\s+(?:the\s+)?{_X}{_E}"), ("govern", rf"{_L}(?:who(?:['’]?s| is)\s+|name\s+)?(?:the\s+)?(?:current\s+|present\s+)?(?P<job>prime minister|pm|chief minister|cm|chancellor|mayor)\s+of\s+(?:the\s+)?{_X}{_E}")]
_KIND = {"population": "population", "people": "population", "area": "area", "size": "area", "height": "height", "elevation": "height", "length": "length", "age": "age", "date of birth": "born", "birthday": "born"}
_MORE = re.compile(rf"{_L}(?:(?:and|what|how|about|is|the|what['’]?s)\s+)*(?:its|their|his|her)\s+(?P<k>{'|'.join(_KIND)}){_E}", re.I)
_HE = re.compile(rf"{_L}(?:how (?P<a>old|tall) (?:is|was) (?:he|she)|(?:and\s+)?(?:his|her) (?P<b>age|height|birth ?day|date of birth)|when (?:was|is) (?:he|she) (?P<c>born)){_E}", re.I)
_ALSO = re.compile(rf"^\W*(?:and|what about|how about|and (?:for|of|in)|also)\s+(?:for |of |in |the )*{_X}{_E}", re.I)
_NOT = re.compile(r"\b(?:my|our|your|his|her|its|their|this|that|these|those|it|he|she|they|you|me|i|we|a|an|average|and|or|vs|than|if|screen|phone|tv|file|universe|sun|each|every|which|all|where|movie|film|show|episode|flight)\b", re.I)
_PROP = {"population": "P1082", "area": "P2046", "height": "P2048", "length": "P2043", "age": "P569", "born": "P569", "died": "P570", "state": "P35", "govern": "P6"}
_UNIT = {"Q11573": 1.0, "Q828224": 1000.0, "Q174728": .01, "Q3710": .3048, "Q253276": 1609.344, "Q712226": 1e6, "Q25343": 1.0, "Q35852": 1e4, "Q232291": 2589988.11, "Q81292": 4046.8564}  # metres and square metres
_FEW = 12  # a name that fewer Wikipedias know may be anybody
OLD = 5  # years: a count of people older than this is better looked up
_shut = 0.0  # until then the database wants to be left alone


def read(text: str, last: dict | None = None) -> dict | None:
    """{kind, x, job}, or None. last: the fact before, for "and its area", "and Sydney?" and "how old is he"."""
    t = " ".join(text.split())
    if len(t) > 110:
        return None
    if last and (m := _HE.match(t)):  # the one in office, or the one that was asked about
        who = last.get("who") or (last["x"] if last["kind"] in ("age", "born", "died") else "")
        return {"kind": {"old": "age", "tall": "height", "age": "age", "height": "height"}.get((m["a"] or m["b"] or m["c"]).lower(), "born"), "x": who, "job": "", **({"id": last["id"]} if last.get("who") and last.get("id") else {})} if who else None
    if last and (m := _MORE.match(t)):
        return {"kind": _KIND[m["k"].lower()], "x": last["x"], "job": ""}
    for kind, rx in _ASKS:
        if m := re.match(rx, t, re.I):
            x = re.sub(r"\s+(?:city|district|country)$", "", m["x"].strip(" .,'’"), flags=re.I)
            if _NOT.search(x) or len(x) < 2 or len(x.split()) > 6:
                return None
            job = {"pm": "prime minister", "cm": "chief minister"}.get((j := (m.groupdict().get("job") or "").lower()), j)
            return {"kind": kind, "x": x, "job": job}
    if last and (m := _ALSO.match(t)) and not _NOT.search(m["x"]) and len(m["x"].split()) <= 4:
        return {"kind": last["kind"], "job": last["job"], "x": m["x"].strip(" .,'’")}
    return None


def _when(t: str) -> tuple[dt.date, str] | None:
    """(for sorting, as it is written): "+2024-06-00T…" is June 2024."""
    m = re.match(r"\+(\d{4})-(\d\d)-(\d\d)T", t)
    if not m:
        return None
    y, mo, d = map(int, m.groups())
    on = dt.date(y, mo or 1, d or 1)
    return on, f"{d} {on:%B} {y}" if d and mo else f"{on:%B} {y}" if mo else str(y)


def _value(c: dict):
    s = c.get("mainsnak") or {}
    return (s.get("datavalue") or {}).get("value") if s.get("snaktype") == "value" else None


def _at(c: dict, prop: str) -> tuple[dt.date, str] | None:
    for q in (c.get("qualifiers") or {}).get(prop) or []:
        if v := (q.get("datavalue") or {}).get("value"):
            return _when(v.get("time", ""))
    return None


def _figure(claims: list[dict], unit: bool) -> tuple[float, str] | None:
    """Of people the newest count, whatever it is ranked: one of 2014 can still be the preferred one. Of sizes the preferred one: a mountain is measured again and again."""
    rows = []
    for c in claims:
        v = _value(c)
        if not isinstance(v, dict) or c.get("rank") == "deprecated":
            continue
        f = _UNIT.get(str(v.get("unit", "")).rpartition("/")[2]) if unit else 1.0
        if f is None:
            continue
        at = _at(c, "P585")
        rows.append((at[0] if at else dt.date.min, c.get("rank") == "preferred", float(v["amount"]) * f, at[1] if at else ""))
    return max(rows, key=lambda r: (r[1], r[0]) if unit else r[:2])[2:] if rows else None


def _n(v: float) -> str:
    return f"{v:,.0f}" if v >= 100 else f"{v:,.1f}".rstrip("0").rstrip(".") if v >= 10 else f"{v:,.2f}".rstrip("0").rstrip(".")


def say(q: dict, name: str, claims: dict, holder=None, today: dt.date | None = None, home: str = "in") -> str:
    """The sentence, or nothing if the database does not say it clearly."""
    k, rows, today = q["kind"], claims.get(_PROP[q["kind"]]) or [], today or dt.date.today()
    if k == "population":
        if not (f := _figure(rows, False)):
            return ""
        n = f[0]
        about = (f", about {_n(n / 1e7)} crore" if home == "in" else f", about {_n(n / 1e9)} billion" if n >= 1e9 else f", about {_n(n / 1e6)} million") if n >= 1e7 else ""
        if not f[1] or today.year - int(f[1][-4:]) >= OLD:
            return ""
        return f"**{name}** has **{n:,.0f}** people{about} ({f[1]})."
    if k in ("area", "height", "length"):
        f = _figure(rows, True) or (_figure(claims.get("P2044") or [], True) if k == "height" else None)
        if not f:
            return ""
        if k == "area":
            return f"**{name}** covers **{_n(f[0] / 1e6)} km²** ({_n(f[0] / 2589988.11)} square miles)." if f[0] >= 1e4 else f"**{name}** covers **{_n(f[0])} m²**."
        if k == "length":
            return f"**{name}** is **{_n(f[0] / 1000)} km** long ({_n(f[0] / 1609.344)} miles)." if f[0] >= 1000 else f"**{name}** is **{_n(f[0])} metres** long ({_n(f[0] / .3048)} feet)."
        feet, inches = divmod(round(f[0] / .0254), 12)
        return f"**{name}** is **{f[0]:.2f} metres** tall ({feet} feet {inches} inches)." if f[0] < 2.8 else f"**{name}** is **{_n(f[0])} metres** high ({_n(f[0] / .3048)} feet)."
    if k in ("age", "born", "died"):
        dates = {p: next((w for c in sorted(claims.get(p) or [], key=lambda c: c.get("rank") != "preferred") if c.get("rank") != "deprecated" and isinstance(v := _value(c), dict) and (w := _when(v.get("time", "")))), None) for p in ("P569", "P570")}
        born, died = dates["P569"], dates["P570"]
        if k == "died":
            return f"**{name}** died on **{died[1]}**." if died and len(died[1].split()) == 3 else f"**{name}** died in **{died[1]}**." if died else ""
        if not born:
            return ""
        exact = len(born[1].split()) == 3
        years = lambda to: to.year - born[0].year - ((to.month, to.day) < (born[0].month, born[0].day))
        on = f"{'on' if exact else 'in'} {born[1]}"
        if died:
            end = f" and died {'on' if len(died[1].split()) == 3 else 'in'} {died[1]}" + (f", at the age of **{years(died[0])}**" if exact and len(died[1].split()) == 3 else "")
            return f"**{name}** was born {on}{end}."
        if today.year - born[0].year > 115:
            return ""
        if not exact:
            return f"**{name}** was born **{on}**, so about {today.year - born[0].year} years ago."
        return f"**{name}** is **{years(today)} years old**, born {on}." if k == "age" else f"**{name}** was born **{on}** and is {years(today)} years old."
    if not holder:
        return ""
    since = holder[1]
    return f"The {q['job']} of {name} is **{holder[0]}**{f', since {since}' if since else ''}."


def _holder(claims: dict, prop: str) -> tuple[str, str] | None:
    """(id, since) of the one who is in office. None if that is not clear."""
    now = [c for c in claims.get(prop) or [] if c.get("rank") != "deprecated" and isinstance(_value(c), dict) and "P582" not in (c.get("qualifiers") or {})]
    if len(now) > 1:
        now = [c for c in now if c.get("rank") == "preferred"]
    return (_value(now[0])["id"], (_at(now[0], "P580") or (None, ""))[1]) if len(now) == 1 else None


async def answer(q: dict, transport=None, home: str = "in", today: dt.date | None = None, kept: dict | None = None) -> tuple[str, str, dict] | None:
    """(what to say, the page it is from, who it is about if that is somebody in office), or None if this is better looked up. kept: what was sent before, so that "and its area" asks for nothing again."""
    kept = {} if kept is None else kept
    for k in [k for k, (at, _) in kept.items() if time.time() - at > 6 * 3600] + list(kept)[:-60]:
        kept.pop(k, None)
    async with httpx.AsyncClient(timeout=6, transport=transport, headers=WHO) as c:
        async def get(**p) -> dict:
            global _shut
            if time.time() < _shut and not transport:
                raise httpx.HTTPError("asked for a pause")
            r = await c.get(URL, params={"format": "json", "language": "en", "languages": "en", **p} if p["action"] == "wbsearchentities" else {"format": "json", "languages": "en", **p})
            if r.status_code in (403, 429, 503):
                wait = r.headers.get("retry-after", "")
                _shut = time.time() + min(max(int(wait) if wait.isdigit() else 60, 30), 3600)
            r.raise_for_status()
            return r.json()
        async def things(ids: list[str]) -> dict:
            if new := [i for i in ids if i not in kept]:
                for i, e in ((await get(action="wbgetentities", ids="|".join(new), props="claims|labels|descriptions|sitelinks")).get("entities") or {}).items():
                    kept[i] = (time.time(), {"id": i, "labels": e.get("labels") or {}, "descriptions": e.get("descriptions") or {}, "links": len(e.get("sitelinks") or {}), "claims": {p: v for p, v in (e.get("claims") or {}).items() if p in (*_PROP.values(), "P2044")}})
            return {i: kept[i][1] for i in ids if i in kept}
        name_ = "?" + q["x"].lower()
        if not q.get("id") and name_ not in kept:
            kept[name_] = (time.time(), (await get(action="wbsearchentities", search=q["x"], limit=10)).get("search") or [])
        found = [] if q.get("id") else kept[name_][1]
        plain = lambda s: re.sub(r"[\W_]+", " ", re.sub(r"^the\s+", "", s.lower())).strip()
        ids = [f["id"] for f in found if plain(q["x"]) in (plain(f.get("label", "")), plain((f.get("match") or {}).get("text", "")))][:6]
        ids = [q["id"]] if q.get("id") else ids
        if not ids:
            return None
        got = await things(ids)
        prop = _PROP[q["kind"]]
        able = [e for i in ids if (e := got.get(i)) and (e["claims"].get(prop) or q["kind"] == "height" and e["claims"].get("P2044"))]
        if not able:
            return None
        able.sort(key=lambda e: -e["links"])
        e, known = able[0], able[0]["links"]
        if known < _FEW or len(able) > 1 and able[1]["links"] * 2 > known:
            return None  # hardly known, or two that are equally well known
        claims, name, holder = e["claims"], (e.get("labels") or {}).get("en", {}).get("value") or q["x"], None
        if q["kind"] in ("state", "govern"):
            who, other = _holder(claims, prop), _holder(claims, "P35" if prop == "P6" else "P6")
            if not who or q["job"] in ("prime minister", "chancellor") and other and other[0] == who[0]:
                return None  # a country without a prime minister
            label = (await things([who[0]])).get(who[0], {}).get("labels", {}).get("en", {}).get("value")
            holder = (label, who[1]) if label else None
        what = (e.get("descriptions") or {}).get("en", {}).get("value", "")
        said = say(q, name, claims, holder, today, home)
        return (said + (f"\n\nThis is about {name}, {what}." if said and what and (len(able) > 1 or plain(name) != plain(q["x"])) else ""), f"https://www.wikidata.org/wiki/{e['id']}", {"who": holder[0], "id": who[0]} if holder else {}) if said else None

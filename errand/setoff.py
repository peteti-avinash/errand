""""My train is at 7 pm from Secunderabad, when should I leave from Gachibowli": counted back from the road on the map.

A model said "45 minutes to an hour, be there 30 to 45 minutes before, so leave between 5:30 and 6". Whoever leaves at 6 misses that train.
The places come from the search of OpenStreetMap, because the weather service knows no suburbs and no stations. Only the names of the two places leave this computer."""
import re

import httpx

from .roads import ROUTE, _straight

FIND = "https://nominatim.openstreetmap.org/search"
_KIND = {"train": ("railway station", "railway", {"station"}, 30), "bus": ("bus station", "amenity", {"bus_station"}, 20), "flight": ("international airport", "aeroway", {"aerodrome"}, 120)}
_ASKS = re.compile(r"\b(?:when|what time|how early|by when)\s+(?:should|shall|do|must|can|to|would)?\s*(?:i|we)?\s*(?:have to|need to|should|must)?\s*(?:leave|start|set off|go|depart|get going|head out)\b", re.I)
_CLOCK = re.compile(r"\b(?:at\s+)?(?:(1[0-2]|0?[1-9])(?:[:.]([0-5]\d))?\s*(am|pm|a\.m\.?|p\.m\.?)(?![a-z])|([01]?\d|2[0-3]):([0-5]\d)\b)", re.I)
_P = r"(?:the\s+)?(?P<{}>(?!(?:the|my|home|here|work|office|at|which|what|when)\b)[a-z][a-z.' -]{{1,34}}?)"
_STOP = r"(?=\s*(?:[,.?!;]|$|\b(?:at|on|when|what|how|by|to|from|and|today|tomorrow|tonight|is|i|we|for|so|if)\b))"
_START = re.compile(rf"\b(?:leave|start|set off|go|depart|get going|head out)\s+(?:(?:from|home from|at)\s+)?{_P.format('a')}{_STOP}|\b(?:i am|i'm|im|i live|we are|staying)\s+(?:in|at|near)\s+{_P.format('b')}{_STOP}", re.I)
_FROM = re.compile(rf"\bfrom\s+{_P.format('p')}{_STOP}", re.I)
_TAIL = re.compile(r"\s+(?:railway station|train station|station|junction|jn|bus stand|bus stop|bus station|international airport|airport)$", re.I)


def read(text: str, last: dict | None = None) -> dict | None:
    """{by: train/bus/flight, at: minutes after midnight, b: the station, a: where from, or "" if that was not said}."""
    t = " ".join(text.replace("’", "'").split())
    if last and not last.get("a") and (m := re.fullmatch(r"\W*(?:(?:from|i am in|i'm in|im in|in|at|near)\s+)?([a-z][a-z.' -]{2,34}?)\W*", t, re.I)) and len(m[1].split()) < 4 and not re.match(r"(?:thanks?|ok|yes|no|never|stop|cancel|leave|what|why|how|when)\b", m[1], re.I):
        return {**last, "a": m[1]}
    kinds = {w.lower() for w in re.findall(r"\b(train|bus|flight)\b", t, re.I)}
    if len(t) > 200 or len(kinds) != 1 or not _ASKS.search(t) or len(times := list(_CLOCK.finditer(t))) != 1:
        return None
    c = times[0]
    at = (int(c[1]) % 12 + (12 if c[3][0].lower() == "p" else 0)) * 60 + int(c[2] or 0) if c[1] else int(c[4]) * 60 + int(c[5])
    t = " ".join((t[:c.start()] + " , " + t[c.end():]).split())
    start = next((m for m in _START.finditer(t) if (m["a"] or m["b"]) and not re.match(r"(?:from|for|to|home)\b", m["a"] or m["b"], re.I)), None)
    a = (start["a"] or start["b"]).strip(" .'-") if start else ""
    places = [p for m in _FROM.finditer(t) if (p := m["p"].strip(" .'-")).lower() != a.lower()]
    if len(places) != 1:
        return None
    return {"by": kinds.pop(), "at": at, "b": _TAIL.sub("", places[0]), "a": _TAIL.sub("", a), "far": bool(re.search(r"\binternational flight\b", text, re.I))}


def clock(n: int) -> str:
    n %= 1440
    return f"{(n // 60 - 1) % 12 + 1}:{n % 60:02d} {'pm' if n >= 720 else 'am'}"


def need(q: dict, km: float, free: float) -> tuple[int, int, int]:
    """Minutes on the road with traffic, minutes to be there early, and when to leave."""
    early = 180 if q["by"] == "flight" and q.get("far") else _KIND[q["by"]][3]
    there = (q["at"] - early) % 1440
    busy = 1.25 if km > 80 else 2.2 if 8 * 60 <= there <= 11 * 60 or 17 * 60 <= there <= 21 * 60 + 30 else 1.5
    road = -(-max(10, free * busy) // 5) * 5
    return int(road), early, int((q["at"] - early - road) // 5 * 5)


async def _place(c: httpx.AsyncClient, words: str, category: str, kinds: set[str], near: dict | None = None) -> dict | None:
    r = await c.get(FIND, params={"q": words, "format": "jsonv2", "limit": "6", "accept-language": "en"})
    r.raise_for_status()
    got = [{"latitude": float(x["lat"]), "longitude": float(x["lon"]), "name": x.get("name") or words} for x in r.json() if x.get("category") == category and (not kinds or x.get("type") in kinds)
           or category == "railway" and re.search(r"\b(?:railway station|junction)\b", x.get("name") or "", re.I)]  # Kacheguda is on the map as a monument
    return min(got, key=lambda p: _straight(p, near)) if got and near else got[0] if got else None


async def answer(q: dict, transport=None) -> tuple[str, str]:
    """What is said, and the address of the road on a map ("" if there is none)."""
    what, category, kinds, early = _KIND[q["by"]]
    if not q["a"]:
        return f"Where do you start from? Then I can count back from {clock(q['at'])}.", ""
    async with httpx.AsyncClient(timeout=8, transport=transport, headers={"User-Agent": "errand/1.0"}) as c:
        b = await _place(c, f"{q['b']} {what}", category, kinds)
        a = await _place(c, q["a"], "place", set(), b) if b else None
        got = {}
        if a and _straight(a, b) < 200:
            r = await c.get(f"{ROUTE}{a['longitude']:.4f},{a['latitude']:.4f};{b['longitude']:.4f},{b['latitude']:.4f}", params={"overview": "false"})
            got = r.json() if r.status_code == 200 else {}
    if got.get("code") != "Ok":
        return (f"I could not find the road from {q['a'].title()} to {q['b'].title()} on the map, so I won't guess a time. Count back from {clock(q['at'])}: {180 if q.get('far') and q['by'] == 'flight' else early} minutes to be there early, "
                "then the drive that your map app shows, and half of that again for traffic."), ""
    km, free = got["routes"][0]["distance"] / 1000, got["routes"][0]["duration"] / 60
    road, early, leave = need(q, km, free)
    url = f"https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route={a['latitude']:.4f},{a['longitude']:.4f};{b['latitude']:.4f},{b['longitude']:.4f}"
    return (f"Leave {a['name']} by **{clock(leave)}**{' the day before' if leave < 0 else ''}.\n\n- {q['by'].capitalize()}: {clock(q['at'])}\n- Be at {b['name']} {early} minutes early: {clock(q['at'] - early)}\n"
            f"- On the road: about {road} minutes for {km:.0f} km. The road alone is {max(5, round(free / 5) * 5)} minutes when it is empty; the rest is my allowance for traffic.\n\nI can't see today's traffic, so look at your map app before you go."), url

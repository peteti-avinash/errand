"""How far one town is from another by road: "how far is warangal from hyderabad". A search took half a minute and found a magazine that said "three hours".

The places come from the same service as the weather, the road from the public route service of OpenStreetMap. Only the two names leave this computer."""
import math
import re

import httpx

from . import weather

ROUTE = "https://router.project-osrm.org/route/v1/driving/"
_NOT = re.compile(r"\b(?:trains?|flights?|fly\w*|plane|bus|buses|metro|ferry|walk\w*|on foot|cycl\w*|ship|maps?|open|show|website|app|formula|moon|sun|earth|mars|venus|jupiter|saturn|stars?|planets?|galaxy|light years?|space|my|our|your|home|here|me|work|there|it|that|this|airport|station|hotel|remind\w*|why|write|translate|cheap\w*|price|fare|cost|petrol|"
                  r"diesel|toll|points?|cities|countries|\d+ and \d+)\b", re.I)
_P = r"(?!(?:the|a|an|to|from|how|what|is|and|by|does|drive|driving|go|get|reach|travel|come)\b)[a-z][a-z.' -]{1,28}?(?:,\s?[a-z][a-z ]{1,20}?)?"
_END = r"(?:\s+(?:by|via)\s+(?:road|car|bike|cab|taxi|own vehicle)|\s+in\s+(?:kms?|kilomet\w+|miles|hours|car)|\s+(?:please|now|exactly|roughly|approx\w*))*\W*$"
_GO = r"(?:to\s+)?(?:drive|go|get|reach|travel|come)?"
_FAR = [re.compile(x + _END, re.I) for x in (
    rf"\bhow\s+(?:far|many\s+k(?:m|ilomet)\w*)\s+(?:is\s+|away\s+is\s+)?(?P<b>{_P})\s+(?:away\s+)?from\s+(?P<a>{_P})", rf"\bhow\s+(?:far|many\s+k(?:m|ilomet)\w*)\s+(?:is\s+(?:it\s+)?)?from\s+(?P<a>{_P})\s+to\s+(?P<b>{_P})", rf"\bhow\s+(?:far|many\s+k(?:m|ilomet)\w*)\s+is\s+(?P<a>{_P})\s+to\s+(?P<b>{_P})",
    rf"\bdistance\s+(?:is\s+)?(?:between|from|of)\s+(?P<a>{_P})\s+(?:to|and|from)\s+(?P<b>{_P})", rf"^\W*(?:what(?:'s|\s+is)\s+(?:the\s+)?)?(?P<a>{_P})\s+to\s+(?P<b>{_P})\s+(?:distance|kms?|road\s+distance|how\s+far|how\s+many\s+kms?)",
    rf"^\W*(?P<a>{_P})\s+(?:nundi|nunchi|nunci|se)\s+(?P<b>{_P})(?:\s+(?:ki|ku|tak|varaku))?\s+(?:entha\s+d(?:oo|u)ram|enta\s+d(?:oo|u)ram|enni\s+k\w+|kitn[aie]\s+(?:door|dur|doori|duri|kms?)|ki\s+d(?:oo|u)ri)(?:\s+(?:hai|undi|untundi))?")]
_LONG = [re.compile(x + _END, re.I) for x in (
    rf"\bhow\s+(?:long|many\s+hours|much\s+time)\s+(?:does\s+it\s+take|will\s+it\s+take|it\s+takes?|is\s+(?:the\s+drive|it)|is\s+the\s+(?:trip|journey))\s*{_GO}\s*from\s+(?P<a>{_P})\s+to\s+(?P<b>{_P})", rf"\bhow\s+(?:long|many\s+hours|much\s+time)\s+(?:does\s+it\s+take|will\s+it\s+take|it\s+takes?)\s+to\s+(?:drive\s+to|go\s+to|get\s+to|reach|travel\s+to)\s+(?P<b>{_P})\s+from\s+(?P<a>{_P})",
    rf"\b(?:driving|travel)\s+time\s+(?:from|between)\s+(?P<a>{_P})\s+(?:to|and)\s+(?P<b>{_P})")]
_NEXT = re.compile(rf"^\W*(?:(?:and|ok|then|what\s+about|how\s+about)\b[\s,]*)*(?P<way>from|to)\s+(?P<p>{_P})" + _END, re.I)
_TIME = re.compile(r"^\W*(?:and\s+)?(?:how\s+(?:long|many\s+hours|much\s+time)(?:\s+(?:does\s+it\s+take|will\s+it\s+take|by\s+(?:car|road)|to\s+drive|is\s+(?:it|the\s+drive)))*)\W*$", re.I)


def read(text: str, last: dict | None = None) -> dict | None:
    """{a, b, want}: from, to, and whether the kilometres ("far") or the hours ("long") were asked for."""
    t = " ".join(text.replace("’", "'").split())
    if len(t) > 110 or _NOT.search(re.sub(r"\b(?:(?:does|will|would)\s+it\s+take|it\s+takes?|is\s+it(?=\s+from))\b", "", t, flags=re.I)) and not (last and _TIME.match(t)):
        return None
    for want, all_ in (("far", _FAR), ("long", _LONG)):
        for rx in all_:
            if m := rx.search(t):
                a, b = m["a"].strip(" .'-"), m["b"].strip(" .'-")
                return {"a": a, "b": b, "want": want} if a.lower() != b.lower() else None
    if last and (m := _NEXT.match(t)):
        return {**last, ("a" if m["way"].lower() == "from" else "b"): m["p"].strip(" .'-")}
    return {**last, "want": "long"} if last and _TIME.match(t) else None


def _straight(p: dict, q: dict) -> float:
    """Kilometres as the crow flies."""
    a, b, c, d = (math.radians(x) for x in (p["latitude"], p["longitude"], q["latitude"], q["longitude"]))
    return 12742 * math.asin(math.sqrt(math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2))


def _sure(p: dict | None) -> bool:
    """A town, and not a far small one that only shares its name with a sight nearby (Golconda is also a village in Illinois)."""
    return bool(p) and str(p.get("feature_code", "PPL")).startswith("PPL") and (weather._near(p) or (p.get("population") or 0) >= 100000)


def _km(x: float) -> str:
    return f"{x:.1f} km" if x < 10 else f"{round(x):,} km"


async def answer(q: dict, transport=None) -> tuple[str, str] | None:
    """What is said, and the address of the same road on a map. None: a place is not known for certain."""
    async with httpx.AsyncClient(timeout=8, transport=transport, headers={"User-Agent": "errand/1.0"}) as c:
        a, b = await weather._find(c, q["a"]), await weather._find(c, q["b"])
        if not _sure(a) or not _sure(b) or (crow := _straight(a, b)) < 1:
            return None
        r = await c.get(f"{ROUTE}{a['longitude']:.4f},{a['latitude']:.4f};{b['longitude']:.4f},{b['latitude']:.4f}", params={"overview": "false", "steps": "true"})
        got = r.json() if r.status_code in (200, 400) else r.raise_for_status() or {}
    name = lambda p: f"{p['name']} ({p['admin1'] if weather._near(p) and p.get('admin1') else p.get('country', '')})"
    url = f"https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route={a['latitude']:.4f},{a['longitude']:.4f};{b['latitude']:.4f},{b['longitude']:.4f}"
    if got.get("code") != "Ok" or any(w.get("distance", 0) > 20000 for w in got.get("waypoints", [])):  # an island, or the other side of a sea
        return (f"I found no road from {name(a)} to {name(b)}. In a straight line it is **{_km(crow)}**.", url) if got.get("code") in ("Ok", "NoRoute", "NoSegment") else None
    way = got["routes"][0]
    n = max(5, round(way["duration"] / 300) * 5)
    drive = f"{n // 60} h {n % 60:02d} min" if n >= 60 else f"{n} min"
    ferry = any(s.get("mode") == "ferry" for leg in way.get("legs", []) for s in leg.get("steps", []))
    if ferry:
        return f"**{_km(way['distance'] / 1000)}** from {name(a)} to {name(b)}, and part of it is on a ferry. With a car that is about {drive}, without waiting. In a straight line it is {_km(crow)}.", url
    if q["want"] == "long":
        return f"About **{drive}** by car from {name(a)} to {name(b)}, for {_km(way['distance'] / 1000)}. That is without traffic or stops, so plan for more.", url
    return f"**{_km(way['distance'] / 1000)}** by road from {name(a)} to {name(b)}. By car that is about {drive} without traffic or stops. In a straight line it is {_km(crow)}.", url
